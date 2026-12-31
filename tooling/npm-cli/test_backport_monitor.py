"""Bounded negative tests for the upstream-identity audit gate."""
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import URLError

import audit_upstream_backport as monitor
import rebuild_distributions as rebuild


class SourceDownloadTests(unittest.TestCase):
    def setUp(self):
        self.source = {"url": "https://registry.npmjs.org/npm/-/npm-12.2.3.tgz",
                       "sha256": monitor.digest(b"archive")}

    def test_only_the_expected_https_source_can_be_requested(self):
        with patch("urllib.request.build_opener") as factory:
            for url in ("http://registry.npmjs.org/npm/-/npm.tgz",
                        "https://registry.npmjs.org.example.org/npm/-/npm.tgz",
                        "https://deb.debian.org/debian/pool/main/n/node-tar/node-tar_1.tgz"):
                with self.subTest(url=url), self.assertRaises(ValueError):
                    rebuild.download("npm", self.source | {"url": url})
            factory.assert_not_called()

    def test_bounded_read_checksum_and_no_redirects(self):
        with patch("urllib.request.build_opener") as factory, patch.object(rebuild, "MAX_SOURCE_BYTES", 7):
            fetch = factory.return_value.open
            fetch.return_value = io.BytesIO(b"archive")
            self.assertEqual(rebuild.download("npm", self.source), b"archive")
            fetch.assert_called_once_with(self.source["url"], timeout=60)
            handler, = factory.call_args.args
            self.assertIsNone(handler.redirect_request(None, None, 302, "", {}, self.source["url"]))
            for data, message in ((b"archive!", "too large"), (b"changed", "checksum")):
                fetch.return_value = io.BytesIO(data)
                with self.subTest(data=data), self.assertRaisesRegex(ValueError, message):
                    rebuild.download("npm", self.source)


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


    def captured_run(self, raw, destination):
        path = self.root / "backport-manifest.json"
        path.write_text(json.dumps(self.manifest))
        with patch("sys.argv", ["audit", str(path), "--installed", str(self.installed),
                                "--response-evidence", str(destination)]), \
                patch("urllib.request.urlopen", return_value=io.BytesIO(raw)):
            monitor.main()

    def test_changed_advisory_retains_exact_response_but_fails(self):
        with tempfile.TemporaryDirectory() as folder:
            destination = Path(folder) / "response.json"
            raw = json.dumps({"tar": [{**self.advisory, "severity": "critical"}]}, indent=2).encode()
            with self.assertRaisesRegex(ValueError, "advisory changed"):
                self.captured_run(raw, destination)
            self.assertEqual(destination.read_bytes(), raw)

    def test_reviewed_advisory_retains_same_bytes(self):
        with tempfile.TemporaryDirectory() as folder:
            destination = Path(folder) / "response.json"
            raw = json.dumps({"tar": [self.advisory]}).encode()
            self.captured_run(raw, destination)
            self.assertEqual(destination.read_bytes(), raw)

    def test_response_evidence_never_overwrites(self):
        with tempfile.TemporaryDirectory() as folder:
            destination = Path(folder) / "response.json"
            destination.write_bytes(b"prior observation")
            with self.assertRaises(FileExistsError):
                self.captured_run(json.dumps({"tar": [self.advisory]}).encode(), destination)
            self.assertEqual(destination.read_bytes(), b"prior observation")

    def test_response_evidence_rejects_source_directory(self):
        destination = self.root / "review.json"
        with self.assertRaisesRegex(ValueError, "outside"):
            self.captured_run(json.dumps({"tar": [self.advisory]}).encode(), destination)
        self.assertFalse(destination.exists())

    def test_ambiguous_or_oversized_response_not_retained(self):
        responses = (b'{"tar": [], "tar": []}', b'{"tar": [null]}',
                     b'{"tar": [], "other": []}', b'{"tar": [NaN]}', b' ' * (256 * 1024 + 1))
        with tempfile.TemporaryDirectory() as folder:
            destination = Path(folder) / "response.json"
            for raw in responses:
                with self.subTest(size=len(raw)), self.assertRaises(ValueError):
                    self.captured_run(raw, destination)
                self.assertFalse(destination.exists())

    def test_package_verification_failure_never_captures(self):
        self.archive.write_bytes(b"not the reviewed archive")
        with tempfile.TemporaryDirectory() as folder:
            destination = Path(folder) / "response.json"
            with self.assertRaisesRegex(ValueError, "archive hash"):
                self.captured_run(json.dumps({"tar": [self.advisory]}).encode(), destination)
            self.assertFalse(destination.exists())


if __name__ == "__main__":
    unittest.main()
