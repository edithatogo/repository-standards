"""Check that reviewed identities never suppress image scanner findings."""

import hashlib
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = spec_from_file_location("wolfi_review", ROOT / "security/offline-ai/provision/review_wolfi_image.py")
REVIEW = module_from_spec(SPEC)
SPEC.loader.exec_module(REVIEW)
BACKPORT_SPEC = spec_from_file_location(
    "cpython_backports", ROOT / "security/offline-ai/provision/cpython_backports.py"
)
BACKPORTS = module_from_spec(BACKPORT_SPEC)
BACKPORT_SPEC.loader.exec_module(BACKPORTS)
IMAGE = "localhost/offline-ai-security@sha256:" + "a" * 64
IMAGE_ID = "sha256:" + "b" * 64


class WolfiReviewTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.evidence = Path(temporary.name)
        self.vulnerability = self.evidence / "vulnerability"
        self.vulnerability.mkdir()

    def write_scan(self, advisories, *, ignored=()):
        report = json.dumps(
            {
                "matches": advisories,
                "ignoredMatches": list(ignored),
                "source": {"target": {"imageID": IMAGE_ID}},
                "distro": {"name": "wolfi"},
            }
        ).encode()
        (self.vulnerability / "grype.json").write_bytes(report)
        (self.vulnerability / "receipt.json").write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "kind": "offline-image-vulnerability-evidence",
                    "status": "review_pending",
                    "image": IMAGE,
                    "image_id": IMAGE_ID,
                    "scope": "all-layers",
                    "last_stage": "complete",
                    "matches": len(advisories),
                    "ignored_matches": len(ignored),
                    "evidence_sha256": {"grype.json": hashlib.sha256(report).hexdigest()},
                    "database_sha256": "c" * 64,
                }
            )
        )

    def test_verified_empty_image_scan_passes(self):
        self.write_scan([])
        self.assertEqual(REVIEW.review_image(IMAGE, self.evidence)["status"], "passed")

    def test_known_and_unknown_versions_remain_blocking(self):
        catalog = json.loads(REVIEW.GLIBC.read_bytes())
        versions = ((catalog["package_version"], "vendor_backport_unverified"), ("2.44-r24", "unreviewed"))
        for version, disposition in versions:
            with self.subTest(version=version):
                self.write_scan([{
                    "vulnerability": {"id": "CVE-2026-100290", "severity": "Low"},
                    "artifact": {"name": "glibc-2.44", "version": version},
                }])
                review = REVIEW.review_image(IMAGE, self.evidence)
                self.assertEqual(review["status"], "blocked")
                self.assertEqual(review["findings"][0]["disposition"], disposition)

    def test_ignored_match_blocks_even_if_matches_is_empty(self):
        self.write_scan([], ignored=[{}])
        self.assertEqual(REVIEW.review_image(IMAGE, self.evidence)["status"], "blocked")

    def test_only_verified_exact_package_findings_are_resolved(self):
        cases = (
            (REVIEW.CPYTHON, "python-3.15", "CVE-2026-103995", "Low"),
            (REVIEW.CPYTHON, "python-3.15", "CVE-2026-107784", "Medium"),
            (REVIEW.GLIBC, "glibc-2.44", "CVE-2026-126765", "Low"),
        )
        for path, package, advisory, severity in cases:
            with self.subTest(advisory=advisory):
                catalog = json.loads(path.read_bytes())
                match = {
                    "vulnerability": {"id": advisory, "severity": severity},
                    "artifact": {"name": package, "version": catalog["package_version"]},
                }
                self.write_scan([match])
                self.assertEqual(REVIEW.review_image(IMAGE, self.evidence)["status"], "blocked")
                proof = {package: catalog}
                reviewed = REVIEW.review_image(IMAGE, self.evidence, backports=proof)
                self.assertEqual(reviewed["status"], "passed")
                self.assertEqual(reviewed["findings"][0]["disposition"], "verified_backport")
                match["artifact"]["version"] += "-different"
                self.write_scan([match])
                self.assertEqual(REVIEW.review_image(IMAGE, self.evidence, backports=proof)["status"], "blocked")

    def test_cpython_backport_rejects_changed_library_bytes(self):
        library = self.evidence / "tarfile.py"
        library.write_bytes(b"reviewed source")
        catalog = {
            "source_commit": "a" * 40,
            "findings": {
                "CVE-2026-107784": {
                    "files": {"tarfile.py": hashlib.sha256(library.read_bytes()).hexdigest()}
                }
            },
        }
        with patch.object(BACKPORTS.sys, "_git", ("", "", "a" * 12)), \
                patch.object(BACKPORTS.sys, "_path0", "", create=True):
            self.assertEqual(BACKPORTS.verify(catalog, self.evidence), ["CVE-2026-107784"])
            library.write_bytes(b"different source")
            with self.assertRaisesRegex(ValueError, "differs from the reviewed fixes"):
                BACKPORTS.verify(catalog, self.evidence)

    def test_iconv_presence_check_requires_both_package_and_file_evidence(self):
        core = "glibc-2.44-2.44-r23\n"
        for packages, files, expected in (
            (core, "", True),
            (core + "glibc-2.44-iconv-2.44-r23\n", "", False),
            (core + "glibc-iconv-2.44-r23\n", "", False),
            (core, "IBM1399.so\n", False),
            ("", "", False),
        ):
            with self.subTest(packages=packages, files=files):
                with patch.object(REVIEW.subprocess, "check_output", side_effect=[packages, files]):
                    self.assertIs(REVIEW.verify_glibc_iconv_absence(["docker", "run"], IMAGE), expected)

    def test_only_verified_absence_for_the_exact_glibc_match_can_pass(self):
        catalog = json.loads(REVIEW.GLIBC.read_bytes())
        match = {
            "vulnerability": {"id": REVIEW.GLIBC_ICONV_ADVISORY, "severity": "Medium"},
            "artifact": {"name": "glibc-2.44", "version": catalog["package_version"]},
        }
        self.write_scan([match])
        self.assertEqual(REVIEW.review_image(IMAGE, self.evidence)["status"], "blocked")
        unresolved = {"glibc-2.44": {**catalog, "iconv_absent": False}}
        self.assertEqual(REVIEW.review_image(IMAGE, self.evidence, backports=unresolved)["status"], "blocked")
        proof = {"glibc-2.44": {**catalog, "iconv_absent": True}}
        review = REVIEW.review_image(IMAGE, self.evidence, backports=proof)
        self.assertEqual(review["status"], "passed")
        self.assertEqual(review["findings"][0]["disposition"], "verified_component_absent")
        for version, severity in (("2.44-r24", "Medium"), (catalog["package_version"], "High")):
            with self.subTest(version=version, severity=severity):
                match["artifact"]["version"] = version
                match["vulnerability"]["severity"] = severity
                self.write_scan([match])
                self.assertEqual(REVIEW.review_image(IMAGE, self.evidence, backports=proof)["status"], "blocked")

    def test_changed_report_or_image_is_rejected(self):
        self.write_scan([])
        with self.assertRaises(ValueError):
            REVIEW.review_image(IMAGE[:-1] + "b", self.evidence)
        contents = self.vulnerability / "grype.json"
        contents.write_bytes(contents.read_bytes() + b" ")
        with self.assertRaises(ValueError):
            REVIEW.review_image(IMAGE, self.evidence)

    def test_installed_image_must_match_the_reviewed_image_id(self):
        self.write_scan([])
        with patch.object(REVIEW.subprocess, "check_output", return_value=IMAGE_ID + "\n"):
            REVIEW.verify_image_identity(IMAGE, self.evidence)
        with patch.object(REVIEW.subprocess, "check_output", return_value="sha256:" + "c" * 64):
            with self.assertRaisesRegex(ValueError, "different installed image"):
                REVIEW.verify_image_identity(IMAGE, self.evidence)
