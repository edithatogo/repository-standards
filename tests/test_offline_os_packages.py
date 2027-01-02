"""Pinned OS preparation tests. Fixtures do not qualify a Docker image."""
from __future__ import annotations

import contextlib
import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.error
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "os_preparation", ROOT / "security/offline-ai/provision/prepare_os_packages.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
PRIVATE = "SYNTHETIC_PRIVATE_DIAGNOSTIC"


class OSPackageTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="os-package-evidence-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source = self.root / "source"
        self.source.mkdir()
        self.base_status = self.root / "base-status"
        self.base_status.write_bytes(b"fixture dpkg status\n")
        self.payloads = {name: ("fixture-" + name).encode()
                         for name in ("git", "libatomic1", "libgomp1")}
        packages = []
        for name, payload in self.payloads.items():
            filename = name + "_1.0-1_amd64.deb"
            packages.append({"name": name, "version": "1.0-1", "architecture": "amd64",
                             "filename": filename,
                             "url": "https://deb.debian.org/debian/pool/main/g/git/" + filename,
                             "size_bytes": len(payload),
                             "sha256": hashlib.sha256(payload).hexdigest()})
        self.catalog = {
            "schema_version": 1, "distribution": "bookworm", "architecture": "amd64",
            "base_image": "docker.io/library/python@sha256:" + "a" * 64,
            "base_status_sha256": hashlib.sha256(self.base_status.read_bytes()).hexdigest(),
            "required_base": {"libstdc++6": "1.0-1", "libgcc-s1": "1.0-1"},
            "packages": packages,
        }
        self.metadata_error = False
        self.installed_error = False
        self.install_error = False
        self.audit_error = False
        self.installed = False
        self.baseline_inventory = None
        self.final_inventory = None
        self.baseline_status = "ii "
        self.final_status = "ii "
        self.final_audit_error = False
        self.native_command = MODULE.command
        self.calls = []
        self.write_catalog()
        (self.source / "base-images.json").write_text(json.dumps(
            {"python": {"reference": self.catalog["base_image"]}}))
        (self.source / "prepare_os_packages.py").write_bytes(Path(MODULE.__file__).read_bytes())
        self.debs = self.source / "debs"
        self.debs.mkdir()
        for package in packages:
            (self.debs / package["filename"]).write_bytes(self.payloads[package["name"]])

    def write_catalog(self):
        (self.source / MODULE.CATALOG).write_text(json.dumps(self.catalog))

    def upgrade_fixture(self, *, target="1:1.0-1+deb13u1", old="1:1.0-1"):
        self.catalog.update({"schema_version": 4, "distribution": "trixie",
                             "base_upgrades": {"libzstd1": old}})
        self.catalog["required_base"]["libzstd1"] = old
        self.catalog["base_installed_package_count"] = len(self.catalog["required_base"])
        self.catalog["packages"] = [p for p in self.catalog["packages"] if p["name"] != "git"]
        (self.debs / "git_1.0-1_amd64.deb").unlink()
        payload = b"fixture-upgraded-zstd"
        self.payloads["libzstd1"] = payload
        filename = f"libzstd1_{target.split(':', 1)[-1]}_amd64.deb"
        self.catalog["packages"].append({
            "name": "libzstd1", "version": target, "architecture": "amd64",
            "filename": filename,
            "url": "https://deb.debian.org/debian-security/pool/updates/main/libz/libzstd/" + filename,
            "size_bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()})
        (self.debs / filename).write_bytes(payload)
        self.payloads["upstream-git"] = b"fixture Git archive"
        self.catalog["git_source"] = {
            "version": "2.56.1", "filename": "git-2.56.1.tar.xz",
            "url": "https://www.kernel.org/pub/software/scm/git/git-2.56.1.tar.xz",
            "size_bytes": len(self.payloads["upstream-git"]),
            "sha256": hashlib.sha256(self.payloads["upstream-git"]).hexdigest(),
            "signature_sha256": "a" * 64, "signer_fingerprint": "B" * 40,
            "tag_commit": "c" * 40,
        }
        self.write_catalog()

    def fake_response(self, request, timeout):
        name = Path(request.full_url).name.split("_")[0]
        if name == self.catalog.get("git_source", {}).get("filename"):
            name = "upstream-git"
        response = io.BytesIO(self.payloads[name])
        response.geturl = lambda: request.full_url
        return response

    def fake_command(self, arguments, *, capture=False):
        args = [str(arg) for arg in arguments]
        self.calls.append(args)
        if args[:2] == ["dpkg-deb", "--field"]:
            package = next(p for p in self.catalog["packages"]
                           if p["filename"] == Path(args[2]).name)
            version = "9.9-1" if self.metadata_error else package["version"]
            return (f"Package: {package['name']}\nVersion: {version}\n"
                    f"Architecture: {package['architecture']}\n").encode()
        if args == ["dpkg", "--print-architecture"]:
            return b"amd64\n"
        if args[:2] == ["dpkg", "--compare-versions"]:
            # The production command intentionally resets PATH inside its image.
            dpkg = shutil.which("dpkg")
            self.assertIsNotNone(dpkg, "Install dpkg for Debian version comparisons")
            return self.native_command([dpkg, *args[1:]], capture=capture)
        if args[:2] == ["dpkg", "--install"]:
            self.assertFalse(capture)
            self.assertEqual({Path(p).name for p in args[2:]},
                             {p["filename"] for p in self.catalog["packages"]})
            if self.install_error:
                raise subprocess.CalledProcessError(1, args, output=PRIVATE, stderr=PRIVATE)
            self.installed = True
            return b""
        if args[0] == "dpkg-query":
            versions = dict(self.catalog["required_base"])
            baseline = self.catalog["schema_version"] == 4 and not self.installed
            if not baseline:
                versions.update({p["name"]: p["version"] for p in self.catalog["packages"]})
            override = self.baseline_inventory if baseline else self.final_inventory
            if override is not None:
                versions = override
            status = self.baseline_status if baseline else self.final_status
            if self.installed_error:
                versions["git"] = "9.9-1"
            return "".join(f"{name}\t{version}\tamd64\t{status}\n"
                           for name, version in sorted(versions.items())).encode()
        if args == ["dpkg", "--audit"]:
            failed = self.audit_error or (self.installed and self.final_audit_error)
            return PRIVATE.encode() if failed else b""
        self.fail("unexpected command")

    def invoke(self, *, install=False):
        receipt = self.root / "receipt.json"
        arguments = (["--install", str(self.source)] if install else
                     ["--destination", str(self.root / "prepared")])
        output, error = io.StringIO(), io.StringIO()
        with (patch.object(MODULE, "HERE", self.source),
              patch.object(MODULE, "BASE_STATUS", self.base_status),
              patch.object(MODULE, "command", side_effect=self.fake_command),
              patch.object(MODULE.urllib.request, "urlopen", side_effect=self.fake_response),
              contextlib.redirect_stdout(output), contextlib.redirect_stderr(error)):
            status = MODULE.main([*arguments, "--receipt", str(receipt)])
        self.assertEqual(output.getvalue(), "")
        self.assertEqual(error.getvalue(), "" if status == 0 else MODULE.ERROR + "\n")
        data = json.loads(receipt.read_text())
        self.assertFalse(data["release_qualified"])
        self.assertFalse(data["runner_registration_qualified"])
        self.assertEqual(receipt.stat().st_mode & 0o777, 0o600)
        return status, data

    def test_preparation_receipt_binds_catalog_and_verified_bytes(self):
        previous = MODULE.os.umask(0)
        try:
            status, receipt = self.invoke()
        finally:
            MODULE.os.umask(previous)
        self.assertEqual((status, receipt["status"]), (0, "prepared"))
        self.assertEqual(receipt["catalog_sha256"],
                         hashlib.sha256((self.source / MODULE.CATALOG).read_bytes()).hexdigest())
        self.assertEqual((self.root / "prepared" / MODULE.CATALOG).read_bytes(),
                         (self.source / MODULE.CATALOG).read_bytes())
        self.assertFalse(any(c[:2] == ["dpkg", "--install"] for c in self.calls))

    def test_install_verifies_baseline_and_records_real_package_versions(self):
        status, receipt = self.invoke(install=True)
        self.assertEqual((status, receipt["status"]), (0, "installed"))
        self.assertEqual(receipt["installed_versions"]["git"], "1.0-1")
        self.assertEqual(receipt["installed_versions"]["libgcc-s1"], "1.0-1")
        self.assertFalse(any("apt" in c[0] or "--force-depends" in c for c in self.calls))

    def test_wrong_base_is_rejected_before_installing_any_package(self):
        self.base_status.write_bytes(b"another image\n")
        status, receipt = self.invoke(install=True)
        self.assertEqual((status, receipt["last_stage"]), (2, "base-status"))
        self.assertEqual(self.calls, [])

    def test_tampered_package_cannot_reach_dpkg_install(self):
        package = self.catalog["packages"][0]
        (self.debs / package["filename"]).write_bytes(b"tampered")
        status, receipt = self.invoke(install=True)
        self.assertEqual((status, receipt["last_stage"]), (2, "package-verification"))
        self.assertFalse(any(c[:2] == ["dpkg", "--install"] for c in self.calls))

    def test_extra_or_symlinked_package_is_rejected(self):
        extra = self.debs / "extra.deb"
        extra.write_bytes(b"extra")
        with self.assertRaises(MODULE.PreparationError):
            MODULE.verify_packages(self.source, self.catalog)
        extra.unlink()
        package = self.catalog["packages"][0]
        target = self.debs / package["filename"]
        target.unlink()
        target.symlink_to(self.base_status)
        with self.assertRaises(MODULE.PreparationError):
            MODULE.verify_packages(self.source, self.catalog)

    def test_deb_identity_must_match_the_catalog(self):
        self.metadata_error = True
        status, receipt = self.invoke(install=True)
        self.assertEqual((status, receipt["last_stage"]), (2, "package-verification"))
        self.assertFalse(any(c[:2] == ["dpkg", "--install"] for c in self.calls))

    def test_dpkg_failure_leaves_private_fixed_failure_receipt(self):
        self.install_error = True
        previous = MODULE.os.umask(0)
        try:
            status, receipt = self.invoke(install=True)
        finally:
            MODULE.os.umask(previous)
        self.assertEqual((status, receipt["status"], receipt["last_stage"]),
                         (2, "failed", "offline-install"))

    def test_wrong_final_version_or_audit_failure_cannot_pass(self):
        for field in ("installed_error", "audit_error"):
            with self.subTest(field=field):
                setattr(self, field, True)
                status, receipt = self.invoke(install=True)
                self.assertEqual((status, receipt["last_stage"]), (2, "installed-versions"))
                (self.root / "receipt.json").unlink()
                setattr(self, field, False)

    def test_catalog_rejects_traversal_duplicate_packages_and_unpinned_sources(self):
        original = copy.deepcopy(self.catalog)
        changes = [("filename", "../git.deb"), ("sha256", "latest"),
                   ("url", "http://deb.debian.org/debian/pool/main/g/git/git_1.0-1_amd64.deb")]
        for field, value in changes:
            with self.subTest(field=field):
                self.catalog = copy.deepcopy(original)
                self.catalog["packages"][0][field] = value
                self.write_catalog()
                with self.assertRaises(MODULE.PreparationError):
                    MODULE.read_catalog(self.source / MODULE.CATALOG)
        self.catalog = copy.deepcopy(original)
        self.catalog["packages"].append(self.catalog["packages"][0])
        self.write_catalog()
        with self.assertRaises(MODULE.PreparationError):
            MODULE.read_catalog(self.source / MODULE.CATALOG)

    def test_download_rejects_non_https_before_request(self):
        destination = self.root / "unused"
        with patch.object(MODULE.urllib.request, "urlopen") as request:
            with self.assertRaises(MODULE.PreparationError):
                MODULE.download({"url": "http://fixture.invalid/archive"}, destination)
        request.assert_not_called()
        self.assertFalse(destination.exists())

    def test_download_size_hash_and_https_redirect_fail_closed(self):
        package = self.catalog["packages"][0]
        good = self.payloads[package["name"]]
        for payload, url in ((good[:-1], package["url"]), (good + b"x", package["url"]),
                             (b"x" * len(good), package["url"]),
                             (good, "http://example.invalid/file")):
            with self.subTest(payload=payload, url=url):
                response = io.BytesIO(payload)
                response.geturl = lambda: url
                target = self.root / "download.deb"
                with patch.object(MODULE.urllib.request, "urlopen", return_value=response):
                    with self.assertRaises(MODULE.PreparationError):
                        MODULE.download(package, target)
                self.assertFalse(target.exists())

    def test_existing_destination_is_never_removed_by_download_failure(self):
        target = self.root / "existing.deb"
        target.write_bytes(b"preserved")
        with self.assertRaises(MODULE.PreparationError):
            MODULE.download(self.catalog["packages"][0], target)
        self.assertEqual(target.read_bytes(), b"preserved")

    def http_failure(self, status):
        error = urllib.error.HTTPError(
            "https://fixture.invalid/" + PRIVATE, status, PRIVATE, {}, None)
        # This authored exception has no transport body to own or consume.
        error.close()
        return error

    def test_failed_download_receipt_binds_asset_without_private_exception(self):
        failed = self.catalog["packages"][1]
        original_response = self.fake_response
        requests = []

        def response(request, timeout):
            requests.append(request.full_url)
            if request.full_url == failed["url"]:
                raise self.http_failure(503)
            return original_response(request, timeout)

        with patch.object(self, "fake_response", side_effect=response):
            status, receipt = self.invoke()
        self.assertEqual((status, receipt["status"], receipt["last_stage"]),
                         (2, "failed", "downloads"))
        self.assertEqual(receipt.get("download_failure"), {
            "asset_index": 1, "asset_sha256": failed["sha256"],
            "category": "http_error", "http_status": 503,
        })
        self.assertEqual(requests, [p["url"] for p in self.catalog["packages"][:2]])
        self.assertNotIn(PRIVATE, json.dumps(receipt))
        self.assertFalse((self.root / "prepared/debs" / failed["filename"]).exists())
        self.assertFalse(any(c[:2] == ["dpkg-deb", "--field"] for c in self.calls))
        self.assertFalse(self.installed)

    def test_download_failure_categories_never_copy_exception_text(self):
        cases = (
            (urllib.error.URLError(PRIVATE), "transport_error"),
            (TimeoutError(PRIVATE), "timeout"),
            (PermissionError(PRIVATE), "local_io_error"),
            (RuntimeError(PRIVATE), "unexpected_error"),
            (KeyboardInterrupt(PRIVATE), "interrupted"),
            (MODULE.PreparationError(PRIVATE), "unexpected_error"),
            (self.http_failure(PRIVATE), "http_error"),
        )
        failed = self.catalog["packages"][0]
        for exception, category in cases:
            with self.subTest(category=category, exception=type(exception).__name__):
                with patch.object(self, "fake_response", side_effect=exception) as request:
                    status, receipt = self.invoke()
                self.assertEqual(status, 2)
                self.assertEqual(receipt.get("download_failure"), {
                    "asset_index": 0, "asset_sha256": failed["sha256"],
                    "category": category,
                })
                request.assert_called_once()
                self.assertNotIn(PRIVATE, json.dumps(receipt))
                self.assertFalse((self.root / "prepared/debs" / failed["filename"]).exists())
                (self.root / "receipt.json").unlink()
                shutil.rmtree(self.root / "prepared")

    def test_download_refusal_receipts_keep_size_hash_redirect_and_cleanup_controls(self):
        failed = self.catalog["packages"][0]
        good = self.payloads[failed["name"]]
        cases = ((good[:-1], failed["url"], "integrity_error"),
                 (good + b"x", failed["url"], "size_limit"),
                 (b"x" * len(good), failed["url"], "integrity_error"),
                 (good, "http://fixture.invalid/" + PRIVATE, "transport_refused"))
        for payload, redirect, category in cases:
            with self.subTest(category=category, payload=payload):
                response = io.BytesIO(payload)
                response.geturl = lambda: redirect
                with patch.object(self, "fake_response", return_value=response) as request:
                    status, receipt = self.invoke()
                self.assertEqual(status, 2)
                self.assertEqual(receipt.get("download_failure"), {
                    "asset_index": 0, "asset_sha256": failed["sha256"],
                    "category": category,
                })
                request.assert_called_once()
                self.assertNotIn(PRIVATE, json.dumps(receipt))
                self.assertFalse((self.root / "prepared/debs" / failed["filename"]).exists())
                self.assertFalse(self.installed)
                (self.root / "receipt.json").unlink()
                shutil.rmtree(self.root / "prepared")

    def test_stream_failure_removes_partial_file_before_recording_failure(self):
        failed = self.catalog["packages"][0]

        class InterruptedBody(io.BytesIO):
            def read(self, size):
                if self.tell():
                    raise TimeoutError(PRIVATE)
                return super().read(1)

        response = InterruptedBody(self.payloads[failed["name"]])
        response.geturl = lambda: failed["url"]
        with patch.object(self, "fake_response", return_value=response) as request:
            status, receipt = self.invoke()
        self.assertEqual(status, 2)
        self.assertEqual(receipt.get("download_failure"), {
            "asset_index": 0, "asset_sha256": failed["sha256"], "category": "timeout",
        })
        request.assert_called_once()
        self.assertFalse((self.root / "prepared/debs" / failed["filename"]).exists())
        self.assertNotIn(PRIVATE, json.dumps(receipt))

    def test_upstream_git_download_failure_uses_final_validated_asset_index(self):
        self.upgrade_fixture()
        source = self.catalog["git_source"]
        original_response = self.fake_response
        requests = []

        def response(request, timeout):
            requests.append(request.full_url)
            if request.full_url == source["url"]:
                raise self.http_failure(404)
            return original_response(request, timeout)

        with patch.object(self, "fake_response", side_effect=response):
            status, receipt = self.invoke()
        self.assertEqual(status, 2)
        self.assertEqual(receipt.get("download_failure"), {
            "asset_index": len(self.catalog["packages"]), "asset_sha256": source["sha256"],
            "category": "http_error", "http_status": 404,
        })
        self.assertEqual(requests, [p["url"] for p in self.catalog["packages"]] + [source["url"]])
        self.assertNotIn(PRIVATE, json.dumps(receipt))
        self.assertFalse((self.root / "prepared" / source["filename"]).exists())

    def test_invalid_catalog_cannot_publish_untrusted_download_identity(self):
        self.catalog["packages"][0]["sha256"] = PRIVATE
        self.write_catalog()
        with patch.object(self, "fake_response") as request:
            status, receipt = self.invoke()
        self.assertEqual((status, receipt["last_stage"]), (2, "catalog"))
        self.assertNotIn("download_failure", receipt)
        self.assertNotIn(PRIVATE, json.dumps(receipt))
        request.assert_not_called()

    def test_successful_preparation_does_not_change_receipt_shape_or_repeat_downloads(self):
        original_response = self.fake_response
        with patch.object(self, "fake_response", side_effect=original_response) as request:
            status, receipt = self.invoke()
        self.assertEqual((status, receipt["status"], receipt["last_stage"]),
                         (0, "prepared", "complete"))
        self.assertEqual(set(receipt), {
            "schema_version", "kind", "status", "last_stage", "release_qualified",
            "runner_registration_qualified", "base_image", "base_status_sha256",
            "catalog_sha256", "preparer_sha256", "base_upgrades", "package_count",
        })
        self.assertEqual(request.call_count, len(self.catalog["packages"]))
        self.assertFalse(self.installed)

    def test_command_failure_does_not_publish_subprocess_output(self):
        output, error = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(error):
            with self.assertRaises(subprocess.CalledProcessError):
                MODULE.command([sys.executable, "-c", "import sys; print('" + PRIVATE
                                + "'); print('" + PRIVATE
                                + "', file=sys.stderr); sys.exit(1)"])
        self.assertEqual(output.getvalue() + error.getvalue(), "")

    def test_schema4_preparation_binds_approved_base_upgrades(self):
        self.upgrade_fixture()
        status, receipt = self.invoke()
        self.assertEqual((status, receipt["status"]), (0, "prepared"))
        self.assertEqual(receipt["base_upgrades"], self.catalog["base_upgrades"])
        self.assertFalse(self.installed)

    def test_schema4_install_checks_complete_original_and_final_inventories(self):
        self.upgrade_fixture()
        with patch.object(MODULE, "installed_git", return_value={"version": "2.56.1"}):
            status, receipt = self.invoke(install=True)
        self.assertEqual((status, receipt["status"]), (0, "installed"))
        self.assertEqual(receipt["base_upgrades"], self.catalog["base_upgrades"])
        expected = self.catalog["required_base"] | {
            p["name"]: p["version"] for p in self.catalog["packages"]}
        self.assertEqual(receipt["installed_versions"], expected)
        queries = [c for c in self.calls if c[0] == "dpkg-query"]
        self.assertEqual(queries, [["dpkg-query", "--show", "--showformat=" + MODULE.QUERY]] * 2)
        self.assertEqual(self.calls.count(["dpkg", "--audit"]), 2)
        comparison = ["dpkg", "--compare-versions", "1:1.0-1+deb13u1", "gt", "1:1.0-1"]
        install = next(c for c in self.calls if c[:2] == ["dpkg", "--install"])
        self.assertLess(self.calls.index(comparison), self.calls.index(install))

    def test_schema4_requires_exact_upgrade_map_and_count(self):
        self.upgrade_fixture()
        original = copy.deepcopy(self.catalog)
        bad_maps = ({}, {"libgcc-s1": "1.0-1", "libzstd1": "1:1.0-1"},
                    {"libzstd1": "1:0.9-1"}, {"libzstd1": True},
                    {"libzstd1": 1}, [], None)
        for value in bad_maps:
            with self.subTest(base_upgrades=value):
                self.catalog = copy.deepcopy(original)
                self.catalog["base_upgrades"] = value
                self.write_catalog()
                with self.assertRaises(MODULE.PreparationError):
                    MODULE.read_catalog(self.source / MODULE.CATALOG)
        for field, value in (("schema_version", True), ("schema_version", 4.0),
                             ("base_installed_package_count", True),
                             ("base_installed_package_count", 3.0),
                             ("base_installed_package_count", 2)):
            with self.subTest(field=field, value=value):
                self.catalog = copy.deepcopy(original)
                self.catalog[field] = value
                self.write_catalog()
                with self.assertRaises(MODULE.PreparationError):
                    MODULE.read_catalog(self.source / MODULE.CATALOG)
        del original["base_upgrades"]
        self.catalog = original
        self.write_catalog()
        with self.assertRaises(MODULE.PreparationError):
            MODULE.read_catalog(self.source / MODULE.CATALOG)

    def test_legacy_catalogs_do_not_gain_overlap_authority(self):
        original = copy.deepcopy(self.catalog)
        for schema in (1, 2, 3):
            with self.subTest(schema=schema):
                self.catalog = copy.deepcopy(original)
                self.catalog["schema_version"] = schema
                self.catalog["distribution"] = "bookworm" if schema == 1 else "trixie"
                self.catalog["required_base"]["libatomic1"] = "0.9-1"
                self.catalog["base_upgrades"] = {"libatomic1": "0.9-1"}
                self.write_catalog()
                with self.assertRaises(MODULE.PreparationError):
                    MODULE.read_catalog(self.source / MODULE.CATALOG)

    def test_legacy_catalogs_still_accept_their_disjoint_package_contracts(self):
        legacy = copy.deepcopy(self.catalog)
        legacy["schema_version"] = 2
        legacy["distribution"] = "trixie"
        legacy["git_executable"] = {"sha256": "a" * 64, "copyright_sha256": "b" * 64}
        self.upgrade_fixture()
        upstream = copy.deepcopy(self.catalog)
        upstream["schema_version"] = 3
        del upstream["base_upgrades"]
        upstream["packages"] = [p for p in upstream["packages"] if p["name"] != "libzstd1"]
        for catalog in (legacy, upstream):
            with self.subTest(schema=catalog["schema_version"]):
                self.catalog = catalog
                self.write_catalog()
                self.assertEqual(MODULE.read_catalog(self.source / MODULE.CATALOG), catalog)

    def test_malformed_catalog_types_fail_as_preparation_errors(self):
        self.upgrade_fixture()
        original = copy.deepcopy(self.catalog)
        mutations = [[], True, original | {"packages": [None]},
                     original | {"base_image": 123},
                     original | {"required_base": {"libgcc-s1": False}}]
        for field, value in (("name", 1), ("version", True), ("url", []),
                             ("sha256", 1), ("size_bytes", True), ("size_bytes", 1.0)):
            catalog = copy.deepcopy(original)
            catalog["packages"][0][field] = value
            mutations.append(catalog)
        for catalog in mutations:
            with self.subTest(catalog=catalog):
                self.catalog = catalog
                self.write_catalog()
                with self.assertRaises(MODULE.PreparationError):
                    MODULE.read_catalog(self.source / MODULE.CATALOG)

    def test_equal_and_debian_order_downgrades_fail_before_install(self):
        self.upgrade_fixture()
        original = copy.deepcopy(self.catalog)
        for target in ("1:1.0-1", "2.0-1", "1:1.0-1~rc1"):
            with self.subTest(target=target):
                self.catalog = copy.deepcopy(original)
                package = self.catalog["packages"][-1]
                package["version"] = target
                package["filename"] = f"libzstd1_{target.split(':', 1)[-1]}_amd64.deb"
                package["url"] = package["url"].rsplit("/", 1)[0] + "/" + package["filename"]
                self.write_catalog()
                self.calls.clear()
                status, receipt = self.invoke(install=True)
                self.assertEqual((status, receipt["last_stage"]), (2, "base-upgrades"))
                self.assertTrue(any(c[:2] == ["dpkg", "--compare-versions"] for c in self.calls))
                self.assertFalse(self.installed)
                (self.root / "receipt.json").unlink()

    def test_schema4_rejects_original_inventory_drift_before_install(self):
        self.upgrade_fixture()
        expected = self.catalog["required_base"]
        variants = (expected | {"unexpected": "1.0-1"},
                    expected | {"libgcc-s1": "9.9-1"},
                    {k: v for k, v in expected.items() if k != "libgcc-s1"})
        for inventory in variants:
            with self.subTest(inventory=inventory):
                self.baseline_inventory = inventory
                status, receipt = self.invoke(install=True)
                self.assertEqual((status, receipt["last_stage"]), (2, "base-versions"))
                self.assertFalse(self.installed)
                (self.root / "receipt.json").unlink()

    def test_schema4_rejects_extra_final_packages_and_unconfigured_statuses(self):
        self.upgrade_fixture()
        expected = self.catalog["required_base"] | {
            p["name"]: p["version"] for p in self.catalog["packages"]}
        for field, value, stage in (
            ("final_inventory", expected | {"unexpected": "1.0-1"}, "installed-versions"),
            ("baseline_status", "iU ", "base-versions"),
            ("final_status", "iU ", "installed-versions"),
            ("final_audit_error", True, "installed-versions"),
        ):
            with self.subTest(field=field):
                previous = getattr(self, field)
                setattr(self, field, value)
                status, receipt = self.invoke(install=True)
                self.assertEqual((status, receipt["last_stage"]), (2, stage))
                (self.root / "receipt.json").unlink()
                setattr(self, field, previous)
                self.installed = False

    def test_hosted_receipt_comparison_binds_upgrade_authority(self):
        script = (ROOT / "security/offline-ai/provision/qualify_hosted.sh").read_text()
        marker = ('python -I - "$evidence/os-packages-prepared.json" '
                  '"$evidence/os-packages.json" <<\'PY\'\n')
        body = script.split(marker, 1)[1].split("\nPY\n", 1)[0]
        prepared = {"status": "prepared", "base_upgrades": {"libzstd1": "1.0-1"}}
        for name in ("base_image", "base_status_sha256", "catalog_sha256", "preparer_sha256", "git_source"):
            prepared[name] = "fixture-" + name
        first, second = self.root / "prepared-receipt.json", self.root / "installed-receipt.json"
        first.write_text(json.dumps(prepared))
        for upgrades, expected_code in ((prepared["base_upgrades"], 0),
                                         ({"libzstd1": "0.9-1"}, 1), ({}, 1)):
            with self.subTest(upgrades=upgrades):
                second.write_text(json.dumps(prepared | {"status": "installed", "base_upgrades": upgrades}))
                result = subprocess.run([sys.executable, "-I", "-", str(first), str(second)],
                                        input=body.encode(), stdout=subprocess.PIPE,
                                        stderr=subprocess.PIPE, timeout=10, check=False)
                self.assertEqual(result.returncode, expected_code)

    def test_committed_catalog_is_bound_to_the_slim_base(self):
        directory = ROOT / "security/offline-ai/provision"
        catalog = MODULE.read_catalog(directory / MODULE.CATALOG)
        bases = json.loads((directory / "base-images.json").read_text())
        self.assertEqual(catalog["base_image"], bases["python"]["reference"])
        self.assertIn("slim-trixie", bases["python"]["source"])
        names = {p["name"] for p in catalog["packages"]}
        self.assertEqual(names, {
            "libatomic1", "libgomp1", "libzstd1", "login.defs", "passwd",
            "libssl3t64", "openssl", "openssl-provider-legacy",
        })
        self.assertEqual(catalog["schema_version"], 4)
        self.assertEqual(catalog["base_upgrades"], {
            "libzstd1": "1.5.7+dfsg-1", "login.defs": "1:4.17.4-2", "passwd": "1:4.17.4-2",
            "libssl3t64": "3.5.9-1~deb13u1", "openssl": "3.5.9-1~deb13u1",
            "openssl-provider-legacy": "3.5.9-1~deb13u1"})
        for package in catalog["packages"]:
            if package["name"] in {"libssl3t64", "openssl", "openssl-provider-legacy"}:
                self.assertEqual(package["version"], "3.5.10-1~deb13u1")
                self.assertEqual(package["source_index"], "trixie-security")
        self.assertFalse(any(n.startswith("libcurl") for n in catalog["required_base"]))
        self.assertEqual(catalog["git_source"]["version"], "2.56.1")
        self.assertIn("3.15.2-trixie", bases["git_builder"]["source"])

    def test_shadow_downloads_retain_the_reviewed_security_update(self):
        catalog = MODULE.read_catalog(ROOT / "security/offline-ai/provision" / MODULE.CATALOG)
        for package in catalog["packages"]:
            if package["name"] not in {"login.defs", "passwd"}:
                continue
            with self.subTest(package=package["name"]):
                self.assertEqual(package["version"], "1:4.17.4-2+deb13u1")
                self.assertEqual(package["source_index"], "trixie-security")
                expected = (
                    "https://snapshot.debian.org/archive/debian-security/"
                    "20261125T163320Z/pool/updates/main/s/shadow/"
                    "login.defs_4.17.4-2%2Bdeb13u1_all.deb"
                    if package["name"] == "login.defs" else
                    "https://deb.debian.org/debian/pool/main/s/shadow/" + package["filename"]
                )
                self.assertEqual(package["url"], expected)

    def test_dated_debian_archives_preserve_the_exact_catalog_contract(self):
        original = copy.deepcopy(self.catalog)
        for prefix in (
            "https://snapshot.debian.org/archive/debian/20261127T203736Z/pool/main/g/git/",
            "https://snapshot.debian.org/archive/debian-security/20261125T163320Z/pool/updates/main/g/git/",
        ):
            with self.subTest(prefix=prefix):
                self.catalog = copy.deepcopy(original)
                package = self.catalog["packages"][0]
                package["url"] = prefix + package["filename"]
                self.write_catalog()
                self.assertEqual(MODULE.read_catalog(self.source / MODULE.CATALOG), self.catalog)
                status, receipt = self.invoke()
                self.assertEqual((status, receipt["status"]), (0, "prepared"))
                shutil.rmtree(self.root / "prepared")
                (self.root / "receipt.json").unlink()

    def test_snapshot_contract_requires_named_archive_timestamp_and_exact_filename(self):
        filename = "git_1.0-1_amd64.deb"
        valid = (
            "https://snapshot.debian.org/archive/debian/"
            "20261127T203736Z/pool/main/g/git/" + filename
        )
        cases = (
            valid.replace("https:", "http:"),
            valid.replace("snapshot.debian.org", "archive.example.invalid"),
            valid.replace("20261127T203736Z/", ""),
            valid.replace("/archive/debian/", "/archive/other/"),
            valid.replace("/pool/main/", "/pool/updates/main/"),
            valid.replace(filename, "git_1.0-2_amd64.deb"),
            valid + "?download=1",
            valid + "#archive",
        )
        for url in cases:
            with self.subTest(url=url):
                self.catalog["packages"][0]["url"] = url
                self.write_catalog()
                with self.assertRaises(MODULE.PreparationError):
                    MODULE.read_catalog(self.source / MODULE.CATALOG)

    def test_upstream_git_rejects_wrong_archive_before_compilation(self):
        catalog = MODULE.read_catalog(ROOT / "security/offline-ai/provision" / MODULE.CATALOG)
        source = catalog["git_source"]
        (self.root / source["filename"]).write_bytes(b"wrong archive")
        with patch.object(MODULE.subprocess, "run") as compiler:
            with self.assertRaisesRegex(MODULE.PreparationError, "git-source-integrity"):
                MODULE.compile_git(self.root, source, self.root)
        compiler.assert_not_called()

    def test_upstream_git_install_binds_copied_executable_to_builder_receipt(self):
        catalog = MODULE.read_catalog(ROOT / "security/offline-ai/provision" / MODULE.CATALOG)
        source = catalog["git_source"]
        binary, notice, receipt = (self.root / name for name in ("git", "copyright", "build.json"))
        binary.write_bytes(b"compiled fixture")
        notice.write_bytes(b"upstream notice")
        identity = MODULE.git_identity(source, binary, notice)
        receipt.write_text(json.dumps({"status": "compiled", "local_git": identity}))
        with (patch.object(MODULE, "GIT_PATH", binary),
              patch.object(MODULE, "GIT_NOTICE", notice),
              patch.object(MODULE, "GIT_BUILD_RECEIPT", receipt),
              patch.object(MODULE, "command", return_value=b"git version 2.56.1\n") as run):
            binary.write_bytes(b"replacement")
            with self.assertRaisesRegex(MODULE.PreparationError, "git-build-identity"):
                MODULE.installed_git(source)
            run.assert_not_called()
            binary.write_bytes(b"compiled fixture")
            self.assertEqual(MODULE.installed_git(source), identity)
        self.assertEqual((self.root / "git-upload-pack").resolve(), binary.resolve())

    def test_local_git_copies_only_hash_verified_executable_and_notice(self):
        binary_content, notice_content = b"git fixture", b"upstream notice"
        binary = self.root / "installed/bin/git"
        notice = self.root / "installed/doc/copyright"
        def extract(arguments):
            self.assertEqual(arguments[:2], ["dpkg-deb", "--extract"])
            root = arguments[-1]
            for path, content in (("usr/bin/git", binary_content),
                                  ("usr/share/doc/git/copyright", notice_content),
                                  ("usr/lib/git-core/git-remote-http", b"unused")):
                target = root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(content)
        record = {"sha256": hashlib.sha256(binary_content).hexdigest(),
                  "copyright_sha256": hashlib.sha256(notice_content).hexdigest()}
        with (patch.object(MODULE, "GIT_PATH", binary), patch.object(MODULE, "GIT_NOTICE", notice),
              patch.object(MODULE, "command", side_effect=extract)):
            with self.assertRaisesRegex(MODULE.PreparationError, "git-executable-integrity"):
                MODULE.local_git(self.debs / "git_1.0-1_amd64.deb", record | {"sha256": "a" * 64})
            self.assertFalse(binary.exists())
            MODULE.local_git(self.debs / "git_1.0-1_amd64.deb", record)
        self.assertEqual(binary.read_bytes(), binary_content)
        self.assertEqual(binary.stat().st_mode & 0o777, 0o755)
        self.assertEqual(notice.read_bytes(), notice_content)
        self.assertEqual({p.name for p in binary.parent.iterdir()}, {"git", "git-upload-pack"})
        self.assertEqual((binary.parent / "git-upload-pack").resolve(), binary.resolve())


if __name__ == "__main__":
    unittest.main()
