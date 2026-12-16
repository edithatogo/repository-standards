"""Bounded negative tests for the upstream-identity audit gate."""
import copy
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import URLError

import audit_upstream_backport as monitor


class MonitorTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.installed = self.root / "installed"
        self.installed.mkdir()
        package = {
            "name": "@fixture/private-backport", "version": "1.0.0", "private": True,
            "x-upstream-security-backport": {"name": "tar", "version": "7.5.24"},
        }
        self.files = {"package.json": json.dumps(package).encode(), "dist/index.js": b"export const fixture = true;\n"}
        for path, value in self.files.items():
            target = self.installed / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(value)
        self.archive = self.root / "backport.tgz"
        self.pack()
        (self.root / "npm.tgz").write_bytes(b"synthetic npm artifact for unit testing")
        (self.root / "patch.txt").write_bytes(b"synthetic patch evidence")
        (self.root / "proof.json").write_text('{"unit_test_fixture": true}')
        self.advisory = {"id": 1, "url": "https://github.com/advisories/GHSA-fixture", "title": "Synthetic test", "severity": "high"}
        self.manifest = {
            "schema_version": 1, "qualification_status": "qualified",
            "upstream": {"name": "tar", "version": "7.5.24"},
            "distribution": {"archive": "backport.tgz", "sha256": monitor.digest(self.archive.read_bytes()),
                "name": package["name"], "version": package["version"]},
            "npm_distribution": {"archive": "npm.tgz", "sha256": monitor.digest((self.root / "npm.tgz").read_bytes())},
            "evidence_files": {name: monitor.digest((self.root / name).read_bytes()) for name in ["patch.txt", "proof.json"]},
            "advisories": {self.advisory["url"]: {
                "upstream_record_sha256": monitor.digest(monitor.canonical(self.advisory)),
                "status": "fixed_in_downstream_distribution", "patches": ["patch.txt"], "validation_evidence": ["proof.json"],
            }},
        }

    def pack(self, duplicate=False):
        with tarfile.open(self.archive, "w:gz") as archive:
            for name, value in self.files.items():
                entry = tarfile.TarInfo("package/" + name)
                entry.size = len(value)
                archive.addfile(entry, io.BytesIO(value))
                if duplicate:
                    archive.addfile(entry, io.BytesIO(value))

    def test_reviewed_identity_and_bytes_pass(self):
        monitor.verify_package(self.root, self.manifest, self.installed)
        self.assertEqual(monitor.verify_advisories([self.advisory], self.manifest), 1)

    def test_unknown_advisory_fails(self):
        unknown = {**self.advisory, "url": "https://github.com/advisories/GHSA-unreviewed"}
        with self.assertRaisesRegex(ValueError, "set changed"):
            monitor.verify_advisories([self.advisory, unknown], self.manifest)

    def test_changed_advisory_fails(self):
        with self.assertRaisesRegex(ValueError, "advisory changed"):
            monitor.verify_advisories([{**self.advisory, "severity": "critical"}], self.manifest)

    def test_unresolved_advisory_fails(self):
        self.manifest["advisories"][self.advisory["url"]]["status"] = "unresolved"
        with self.assertRaisesRegex(ValueError, "Unresolved"):
            monitor.verify_advisories([self.advisory], self.manifest)

    def test_missing_validation_declaration_fails(self):
        self.manifest["advisories"][self.advisory["url"]]["validation_evidence"] = []
        with self.assertRaisesRegex(ValueError, "lacks patch"):
            monitor.verify_advisories([self.advisory], self.manifest)

    def test_missing_evidence_file_fails(self):
        (self.root / "proof.json").unlink()
        with self.assertRaises(OSError):
            monitor.verify_package(self.root, self.manifest, self.installed)

    def test_changed_installed_bytes_fail(self):
        (self.installed / "dist/index.js").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "bytes differ"):
            monitor.verify_package(self.root, self.manifest, self.installed)

    def test_extra_installed_file_fails(self):
        (self.installed / "unexpected.js").write_bytes(b"extra")
        with self.assertRaisesRegex(ValueError, "extra or missing"):
            monitor.verify_package(self.root, self.manifest, self.installed)

    def test_duplicate_archive_member_fails(self):
        self.pack(duplicate=True)
        self.manifest["distribution"]["sha256"] = monitor.digest(self.archive.read_bytes())
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            monitor.verify_package(self.root, self.manifest, self.installed)

    def test_evidence_symlink_inside_root_fails(self):
        (self.root / "alias").symlink_to(self.root / "proof.json")
        with self.assertRaisesRegex(ValueError, "symlink"):
            monitor.checked_path(self.root, "alias")

    def test_changed_archive_fails(self):
        self.archive.write_bytes(self.archive.read_bytes() + b"changed")
        with self.assertRaisesRegex(ValueError, "archive hash"):
            monitor.verify_package(self.root, self.manifest, self.installed)

    def test_changed_npm_archive_fails(self):
        (self.root / "npm.tgz").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "npm archive"):
            monitor.verify_package(self.root, self.manifest, self.installed)

    def test_network_failure_is_not_a_success(self):
        path = self.root / "backport-manifest.json"
        path.write_text(json.dumps(self.manifest))
        with patch("sys.argv", ["audit", str(path), "--installed", str(self.installed)]), \
                patch("urllib.request.urlopen", side_effect=URLError("offline")):
            with self.assertRaises(URLError):
                monitor.main()


if __name__ == "__main__":
    unittest.main()
