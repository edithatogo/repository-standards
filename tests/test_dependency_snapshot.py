"""Functional contracts for frozen Grype inputs; unit fixtures execute no scanner."""

import copy
import datetime as dt
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import dependency_snapshot as snapshot


NOW = dt.datetime(2026, 12, 29, 2, 0, tzinfo=dt.timezone.utc)
STATUS = {"schemaVersion": "v6.1.10", "built": "2026-12-29T00:00:00Z", "valid": True}
ACQUIRED = "2026-12-29T01:00:00Z"


class FreshnessTests(unittest.TestCase):
    def test_current_uses_actual_clock_and_replay_retains_original_clock(self):
        current = snapshot.freshness(STATUS, ACQUIRED, "current", now=NOW)
        replay = snapshot.freshness(STATUS, ACQUIRED, "replay", as_of=current["assessed_at"],
                                    now=NOW + dt.timedelta(days=30))
        self.assertTrue(current["current_exposure"])
        self.assertFalse(replay["current_exposure"])
        self.assertEqual(current["database_age_hours"], replay["database_age_hours"])
        self.assertEqual(current["database_age_hours"], 2)

    def test_backdating_current_and_replay_without_date_are_errors(self):
        with self.assertRaises(snapshot.SnapshotError):
            snapshot.freshness(STATUS, ACQUIRED, "current", as_of=ACQUIRED, now=NOW)
        with self.assertRaises(snapshot.SnapshotError):
            snapshot.freshness(STATUS, ACQUIRED, "replay", now=NOW)

    def test_stale_current_future_and_pre_acquisition_replay_are_errors(self):
        cases = [
            (STATUS, ACQUIRED, "current", None, NOW + dt.timedelta(days=6)),
            (STATUS, ACQUIRED, "current", None, NOW - dt.timedelta(days=1)),
            (STATUS, ACQUIRED, "replay", "2026-12-28T00:00:00Z", NOW),
            ({**STATUS, "valid": False}, ACQUIRED, "current", None, NOW),
        ]
        for status, acquired, purpose, as_of, now in cases:
            with self.subTest(purpose=purpose, as_of=as_of), self.assertRaises(snapshot.SnapshotError):
                snapshot.freshness(status, acquired, purpose, as_of=as_of, now=now)

    def test_timestamp_requires_timezone_and_utc(self):
        for date in ("2026-12-29T01:00:00", "not-a-time", True, "2026-12-29T01:00:00+10:00"):
            with self.subTest(date=date), self.assertRaises(snapshot.SnapshotError):
                snapshot.freshness(STATUS, date, "current", now=NOW)


class ListingTests(unittest.TestCase):
    def setUp(self):
        self.row = {"status": "active", "schemaVersion": "v6.1.10", "built": STATUS["built"],
                    "path": "grype-db_v6_2026-12-29T00:00:00Z_1.tar.gz", "checksum": "sha256:" + "a" * 64}

    def test_official_relative_archive_selection(self):
        selected = snapshot.select_database([self.row])
        self.assertEqual(selected["sha256"], "a" * 64)
        self.assertEqual(selected["url"], snapshot.DATABASE_ORIGIN + self.row["path"])

    def test_compatible_patch_and_zstandard_archive_selection(self):
        row = {**self.row, "schemaVersion": "v6.1.11", "path": "vulnerability-db_v6.1.11_2026-12-29T00:00:00Z_1.tar.zst"}
        selected = snapshot.select_database([row])
        self.assertEqual(selected["schema_version"], "v6.1.11")
        self.assertTrue(selected["url"].endswith(".tar.zst"))

    def test_missing_ambiguous_inactive_and_non_sha256_selection_fail(self):
        for rows in ([], [self.row, self.row], [{**self.row, "status": "eol"}],
                     [{**self.row, "checksum": "xxh64:1234"}],
                     [{**self.row, "schemaVersion": "v5.0.0"}], [{**self.row, "extra": "unknown"}]):
            with self.subTest(rows=rows), self.assertRaises(snapshot.SnapshotError):
                snapshot.select_database(rows)

    def test_only_bounded_official_archive_basename(self):
        for path in ("../db.tar.gz", "https://example.invalid/db.tar.gz", "/db.tar.gz", "db.tar.gz?x=1",
                     "cache/db.tar.gz", "x" * 300 + ".tar.gz", "db.tar.gz\n"):
            with self.subTest(path=path), self.assertRaises(snapshot.SnapshotError):
                snapshot.select_database([{**self.row, "path": path}])


class FileTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_regular_file_identity_and_bound(self):
        path = self.root / "input"
        path.write_bytes(b"fixture")
        self.assertEqual(snapshot.file_identity(path, 7),
                         {"size": 7, "sha256": hashlib.sha256(b"fixture").hexdigest()})
        with self.assertRaises(snapshot.SnapshotError):
            snapshot.file_identity(path, 6)

    def test_symlink_and_duplicate_json_keys_fail(self):
        path = self.root / "input"
        path.write_text('{"x":1,"x":2}')
        with self.assertRaises(snapshot.SnapshotError):
            snapshot.read_json(path)
        link = self.root / "link"
        link.symlink_to(path)
        with self.assertRaises(snapshot.SnapshotError):
            snapshot.file_identity(link, 100)

    def test_output_cannot_replace_existing_or_source_checkout(self):
        output = self.root / "output"
        snapshot.new_directory(output)
        with self.assertRaises(snapshot.SnapshotError):
            snapshot.new_directory(output)
        checkout = self.root / "checkout"
        checkout.mkdir()
        (checkout / ".git").mkdir()
        with self.assertRaises(snapshot.SnapshotError):
            snapshot.new_directory(checkout / "reports", protected=(checkout,))


class ResultTests(unittest.TestCase):
    def test_result_order_is_canonical_without_dropping_native_findings(self):
        matches = [{"vulnerability": {"id": "TEST-B", "severity": "High"}, "artifact": {"name": "b"}},
                   {"vulnerability": {"id": "TEST-A", "severity": "Low"}, "artifact": {"name": "a"}}]
        first = {"matches": matches, "ignoredMatches": [], "descriptor": {"timestamp": "first"}}
        second = copy.deepcopy(first)
        second["matches"].reverse()
        second["descriptor"]["timestamp"] = "second"
        self.assertEqual(snapshot.normalized_findings(first), snapshot.normalized_findings(second))
        self.assertEqual(len(snapshot.normalized_findings(first)["matches"]), 2)
        self.assertEqual(first["matches"], matches)

    def test_suppression_and_missing_matches_are_errors(self):
        for report in ({}, {"matches": [], "ignoredMatches": [{"reason": "unreviewed"}]}):
            with self.subTest(report=report), self.assertRaises(snapshot.SnapshotError):
                snapshot.normalized_findings(report)

    def test_profile_preserves_distinct_inventory_owners_and_no_upload(self):
        profile = snapshot.load_profile()
        self.assertEqual(profile["built_inventory_owner"], "grype")
        self.assertEqual(profile["source_owners"], {"pypi": "pip-audit", "npm": "npm-audit", "cargo": "cargo-audit"})
        self.assertEqual(profile["osv"]["activation"], "held")
        self.assertFalse(profile["sarif_upload"])
        self.assertFalse(profile["vex_suppression"])
        self.assertEqual(profile["reachability"], "unknown")
        self.assertEqual(profile["max_database_age_hours"], 120)


class SnapshotBindingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.profile = snapshot.load_profile()

    def test_compressed_installed_cache_roundtrip_preserves_exact_bytes(self):
        cache = self.root / "original"
        (cache / "6").mkdir(parents=True)
        (cache / "6/vulnerability.db").write_bytes(b"ordinary inert database fixture" * 100)
        (cache / "6/import.json").write_text('{"source":"manual import"}')
        archive = self.root / "installed.tar.zst"
        records = snapshot._pack_cache(cache, archive, self.profile)
        restored = self.root / "restored"
        snapshot._unpack_cache(archive, restored, records, self.profile)
        for name in snapshot.CACHE_FILES:
            self.assertEqual((cache / name).read_bytes(), (restored / name).read_bytes())

    def test_cache_digest_mismatch_is_an_error(self):
        cache = self.root / "original"
        (cache / "6").mkdir(parents=True)
        (cache / "6/vulnerability.db").write_bytes(b"inert database")
        (cache / "6/import.json").write_text('{}')
        archive = self.root / "installed.tar.zst"
        records = snapshot._pack_cache(cache, archive, self.profile)
        records["6/vulnerability.db"]["sha256"] = "0" * 64
        with self.assertRaises(snapshot.SnapshotError):
            snapshot._unpack_cache(archive, self.root / "restored", records, self.profile)

    def test_evaluation_output_inside_snapshot_is_rejected_before_creation(self):
        root = self.root / "snapshot"
        root.mkdir()
        with self.assertRaisesRegex(snapshot.SnapshotError, "input_output_overlap"):
            snapshot.evaluate(root, "a" * 64, self.root / "input.json", root / "report",
                              source_sha="a" * 40, scope="qualification-fixture")
        self.assertFalse((root / "report").exists())

    def test_missing_snapshot_preserves_error_and_never_runs_engine(self):
        output = self.root / "report"
        with mock.patch.object(snapshot, "network_isolated", return_value=True), \
                mock.patch.object(snapshot, "_run", side_effect=AssertionError("engine must not run")):
            result = snapshot.evaluate(self.root / "missing", "a" * 64, self.root / "input.json", output,
                                       source_sha="a" * 40, scope="qualification-fixture")
        self.assertEqual(result["outcome"], "error")
        self.assertFalse(result["release_authorized"])
        self.assertEqual(snapshot.read_json(output / "policy.json"), result)

    def test_live_network_is_rejected_without_starting_engine(self):
        with mock.patch.object(snapshot, "network_isolated", return_value=False), \
                mock.patch.object(snapshot, "_run", side_effect=AssertionError("engine must not run")):
            result = snapshot.evaluate(self.root / "snapshot", "a" * 64, self.root / "input.json", self.root / "report",
                                       source_sha="a" * 40, scope="qualification-fixture")
        self.assertEqual(result["error_code"], "network_namespace_required")

    def test_profile_boolean_version_is_rejected(self):
        with mock.patch.object(snapshot, "read_json", return_value={**self.profile, "schema_version": True}):
            with self.assertRaises(snapshot.SnapshotError):
                snapshot.load_profile()

    def test_snapshot_manifest_digest_and_boolean_version_fail_before_files(self):
        root = self.root / "snapshot"
        root.mkdir()
        value = {"schema_version": True, "tool": {"name": "grype", "version": snapshot.grype.TOOLS["grype"]["version"]},
                 "platform": "linux-x86_64", "acquired_at": ACQUIRED, "profile_sha256": "a" * 64,
                 "config_sha256": "a" * 64, "database": {}, "files": {}, "installed": {}, "retained_bytes": 1}
        raw = snapshot.canonical(value)
        (root / "snapshot.json").write_bytes(raw)
        for digest in ("0" * 64, hashlib.sha256(raw).hexdigest()):
            with self.subTest(digest=digest), self.assertRaises(snapshot.SnapshotError):
                snapshot.validate_snapshot(root, digest)


class OriginalReceiptTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "original.json"
        self.bindings = {"snapshot_sha256": "a" * 64, "inventory_sha256": "b" * 64,
                         "source_sha": "c" * 40, "config_sha256": "d" * 64, "tool_sha256": "e" * 64}
        self.original = {"schema_version": 1, "execution": "completed", "purpose": "current",
                         "current_exposure": True, "release_authorized": False, "outcome": "findings",
                         "assessed_at": NOW.isoformat(), "normalized_results_sha256": "f" * 64, **self.bindings}

    def save(self, value):
        raw = snapshot.canonical(value)
        self.path.write_bytes(raw)
        return hashlib.sha256(raw).hexdigest()

    def test_replay_binds_original_assessment_and_result(self):
        digest = self.save(self.original)
        original, assessment = snapshot.replay_assessment(self.path, digest, self.bindings, STATUS, ACQUIRED,
                                                          now=NOW + dt.timedelta(days=30))
        self.assertEqual(original["normalized_results_sha256"], "f" * 64)
        self.assertEqual(assessment["assessed_at"], self.original["assessed_at"])
        self.assertFalse(assessment["current_exposure"])

    def test_changed_receipt_source_inventory_snapshot_or_time_is_rejected(self):
        digest = self.save(self.original)
        with self.assertRaises(snapshot.SnapshotError):
            snapshot.replay_assessment(self.path, "0" * 64, self.bindings, STATUS, ACQUIRED, now=NOW)
        for key in self.bindings:
            with self.subTest(key=key), self.assertRaises(snapshot.SnapshotError):
                snapshot.replay_assessment(self.path, digest, {**self.bindings, key: "different"}, STATUS, ACQUIRED, now=NOW)
        with self.assertRaises(snapshot.SnapshotError):
            snapshot.replay_assessment(self.path, digest, self.bindings, STATUS, ACQUIRED, as_of=ACQUIRED, now=NOW)

    def test_incomplete_or_already_historical_receipt_cannot_be_original(self):
        for changed in ({"execution": "error"}, {"purpose": "replay"}, {"current_exposure": False},
                        {"schema_version": True}, {"normalized_results_sha256": None}):
            digest = self.save({**self.original, **changed})
            with self.subTest(changed=changed), self.assertRaises(snapshot.SnapshotError):
                snapshot.replay_assessment(self.path, digest, self.bindings, STATUS, ACQUIRED, now=NOW)


class CompleteManifestTests(unittest.TestCase):
    """Small byte fixtures validate identities only; they never execute as a DB/tool."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.profile = copy.deepcopy(snapshot.load_profile())
        tool, database = b"inert tool archive", b"inert database archive"
        self.profile["grype_archive_size"] = len(tool)
        self.addCleanup(mock.patch.stopall)
        mock.patch.object(snapshot, "load_profile", return_value=self.profile).start()
        mock.patch.dict(snapshot.grype.TOOLS["grype"], {"amd64": hashlib.sha256(tool).hexdigest()}).start()
        self.row = {"status": "active", "schemaVersion": "v6.1.10", "built": STATUS["built"],
                    "path": "fixture.tar.gz", "checksum": "sha256:" + hashlib.sha256(database).hexdigest()}
        payloads = {"grype.tar.gz": tool, "database.archive": database, "installed-cache.tar.zst": b"inert installed cache",
                    "database-list.json": snapshot.canonical([self.row]), "database-status.json": snapshot.canonical(STATUS),
                    "grype-version.json": snapshot.canonical({"version": snapshot.grype.TOOLS["grype"]["version"]})}
        for name, content in payloads.items():
            (self.root / name).write_bytes(content)
        files = {name: {"size": len(content), "sha256": hashlib.sha256(content).hexdigest()} for name, content in payloads.items()}
        self.manifest = {"schema_version": 1, "tool": {"name": "grype", "version": snapshot.grype.TOOLS["grype"]["version"]},
                         "platform": "linux-x86_64", "acquired_at": ACQUIRED,
                         "profile_sha256": snapshot.file_identity(snapshot.PROFILE, snapshot.MAX_JSON)["sha256"],
                         "config_sha256": hashlib.sha256(snapshot.CONFIG.encode()).hexdigest(),
                         "database": snapshot.select_database([self.row]), "files": files,
                         "installed": {name: {"size": 1, "sha256": "a" * 64} for name in snapshot.CACHE_FILES},
                         "retained_bytes": sum(item["size"] for item in files.values())}

    def save(self):
        raw = snapshot.canonical(self.manifest)
        (self.root / "snapshot.json").write_bytes(raw)
        return hashlib.sha256(raw).hexdigest()

    def test_complete_bound_file_set_and_changes(self):
        digest = self.save()
        self.assertEqual(snapshot.validate_snapshot(self.root, digest), self.manifest)
        (self.root / "database.archive").write_bytes(b"changed bytes")
        with self.assertRaises(snapshot.SnapshotError):
            snapshot.validate_snapshot(self.root, digest)

    def test_extra_file_is_not_an_accepted_snapshot(self):
        digest = self.save()
        (self.root / "extra").write_text("fixture")
        with self.assertRaisesRegex(snapshot.SnapshotError, "snapshot_file_set"):
            snapshot.validate_snapshot(self.root, digest)

    def test_each_archive_limit_is_enforced_during_validation(self):
        digest = self.save()
        for limit in ("database_archive_bytes", "installed_archive_bytes"):
            with self.subTest(limit=limit), mock.patch.dict(self.profile["limits"], {limit: 1}):
                with self.assertRaisesRegex(snapshot.SnapshotError, "invalid_snapshot_file_identity"):
                    snapshot.validate_snapshot(self.root, digest)

    def test_version_metadata_has_a_small_independent_limit(self):
        self.manifest["files"]["grype-version.json"]["size"] = snapshot.MAX_JSON + 1
        with self.assertRaisesRegex(snapshot.SnapshotError, "invalid_snapshot_file_identity"):
            snapshot.validate_snapshot(self.root, self.save())


class AcquisitionFailureTests(unittest.TestCase):
    def test_native_failure_diagnostics_survive_temporary_cleanup(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "partial"
            output.mkdir()
            with self.assertRaisesRegex(snapshot.SnapshotError, "database_import_failed"):
                with snapshot.acquisition_workspace(output) as work:
                    (work / "import.log").write_text("inert native failure fixture")
                    (work / "import.log.stderr").write_text("inert diagnostic")
                    raise snapshot.SnapshotError("database_import_failed")
            self.assertFalse(work.exists())
            self.assertEqual((output / "failure-diagnostics/import.log.stderr").read_text(), "inert diagnostic")
            self.assertFalse(snapshot.read_json(output / "failure-diagnostics/failure.json")["snapshot_accepted"])
            self.assertFalse((output / "snapshot.json").exists())


class ActionResultTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.report = {"matches": [{"vulnerability": {"id": "TEST-FIXTURE", "severity": "Critical"}}], "ignoredMatches": []}
        report_raw = snapshot.canonical(self.report)
        (self.root / "report.json").write_bytes(report_raw)
        self.expected = {"source_sha": "a" * 40, "snapshot_sha256": "b" * 64, "inventory_scope": "qualification-fixture",
                         "purpose": "current", "mode": "enforce", "severity_cutoff": "critical"}
        self.receipt = {"schema_version": 1, "execution": "completed", "scanner_exit_code": 2,
                        "report_sha256": hashlib.sha256(report_raw).hexdigest(), **self.expected,
                        **snapshot.grype.evaluate(self.report, 2, "critical", "enforce")}

    def save(self):
        (self.root / "policy.json").write_bytes(snapshot.canonical(self.receipt))

    def test_findings_exit_requires_consistent_fresh_receipt(self):
        self.save()
        code, outputs = snapshot.action_result(self.root, 1, self.expected)
        self.assertEqual(code, 1)
        self.assertIn("receipt-sha256", outputs)

    def test_missing_receipt_startup_or_reused_output_failure_is_error_two(self):
        self.assertEqual(snapshot.action_result(self.root, 1, self.expected), (2, {"exit-code": "2"}))
        self.save()
        for code in (0, 2, 127):
            with self.subTest(code=code):
                self.assertEqual(snapshot.action_result(self.root, code, self.expected), (2, {"exit-code": "2"}))

    def test_policy_counts_and_source_binding_are_recomputed(self):
        for changed in ({"blocking_matches": 2}, {"outcome": "pass"}, {"matches": 5},
                        {"severities": {}}, {"source_sha": "c" * 40}, {"execution": "error"}):
            with self.subTest(changed=changed), mock.patch.dict(self.receipt, changed):
                self.save()
                self.assertEqual(snapshot.action_result(self.root, 1, self.expected), (2, {"exit-code": "2"}))

    def test_report_change_cannot_reuse_the_original_receipt(self):
        self.save()
        (self.root / "report.json").write_bytes(snapshot.canonical({"matches": [], "ignoredMatches": []}))
        self.assertEqual(snapshot.action_result(self.root, 1, self.expected), (2, {"exit-code": "2"}))


if __name__ == "__main__":
    unittest.main()
