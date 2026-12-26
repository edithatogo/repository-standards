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
        for version, disposition in (("2.44-r23", "vendor_backport_unverified"), ("2.44-r24", "unreviewed")):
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

    def test_every_sqlite_update_needs_the_exact_package_and_runtime_proof(self):
        proof = json.loads(REVIEW.SQLITE.read_bytes())
        catalog = json.loads((REVIEW.SQLITE.parent / "wolfi-image-review.json").read_bytes())["findings"]
        expected = {"CVE-2026-152923", "CVE-2026-154739", "CVE-2026-154740",
                    "CVE-2026-154741", "CVE-2026-154742"}
        self.assertEqual(set(proof["findings"]), expected)
        self.assertEqual(len(set(proof["findings"].values())), 4)
        matches = []
        for key, sha in proof["findings"].items():
            row = catalog[key]
            self.assertRegex(sha, "^[0-9a-f]{40}$")
            self.assertEqual(row["source"], "https://github.com/sqlite/sqlite/commit/" + sha)
            self.assertEqual(row["disposition"], "replacement_pending")
            matches.append({"vulnerability": {"id": key, "severity": row["severity"]},
                            "artifact": {"name": "sqlite-libs", "version": proof["package_version"]}})
        self.write_scan(matches)
        self.assertEqual(REVIEW.review_image(IMAGE, self.evidence)["status"], "blocked")
        for key in expected:
            subset = {k: v for k, v in proof["findings"].items() if k != key}
            partial = {"sqlite-libs": dict(proof, findings=subset)}
            held = REVIEW.review_image(IMAGE, self.evidence, backports=partial)
            self.assertEqual(held["status"], "blocked")
            self.assertEqual(len(held["findings"]), len(matches))
        complete = {"sqlite-libs": proof}
        self.assertEqual(REVIEW.review_image(IMAGE, self.evidence, backports=complete)["status"], "passed")
        matches[0]["vulnerability"]["severity"] = "Unknown"
        self.write_scan(matches)
        self.assertEqual(REVIEW.review_image(IMAGE, self.evidence, backports=complete)["status"], "blocked")

    def test_each_runtime_probe_checks_row_identity_and_real_search_output(self):
        query = "SELECT rowid, typeof(t1), substr(highlight(t1,0,'[',']'),1,7) FROM t1('alpha')"
        for file in ("Base.Dockerfile", "build-sqlite.sh", "review_wolfi_image.py"):
            with self.subTest(source=file):
                data = (REVIEW.SQLITE.parent / file).read_text()
                self.assertEqual(data.count(query), 1)
                self.assertIn("[(1, 'null', '[alpha]')]", data)
                self.assertIn("no such cursor", data)
                self.assertNotIn("no such cursor:", data)

    def test_sqlite_requires_exact_backport_proof(self):
        catalog = json.loads(REVIEW.SQLITE.read_bytes())
        match = {
            "vulnerability": {"id": "CVE-2026-152923", "severity": "Medium"},
            "artifact": {"name": "sqlite-libs", "version": catalog["package_version"]},
        }
        self.write_scan([match])
        self.assertEqual(REVIEW.review_image(IMAGE, self.evidence)["status"], "blocked")
        proof = {"sqlite-libs": catalog}
        reviewed = REVIEW.review_image(IMAGE, self.evidence, backports=proof)
        self.assertEqual(reviewed["status"], "passed")
        self.assertEqual(reviewed["findings"][0]["disposition"], "verified_backport")
        match["artifact"]["version"] += "-different"
        self.write_scan([match])
        self.assertEqual(REVIEW.review_image(IMAGE, self.evidence, backports=proof)["status"], "blocked")

    def test_sqlite_checks_library_manifest_sbom_and_probe(self):
        catalog = json.loads(REVIEW.SQLITE.read_bytes())
        files = catalog["files"]
        self.assertEqual(set(files), {
            "/usr/lib/libsqlite3.so.3.55.0",
            "/usr/share/doc/sqlite-local.sha256",
            "/var/lib/db/sbom/sqlite-libs-3.55.0-r0.spdx.json",
        })
        self.assertNotEqual(files["/usr/lib/libsqlite3.so.3.55.0"], catalog["original_files"]["/usr/lib/libsqlite3.so.3.55.0"])
        checksums = "".join(f"{digest}  {name}\n" for name, digest in files.items())
        with patch.object(REVIEW.subprocess, "check_output", return_value=checksums) as command, \
             patch.object(REVIEW.subprocess, "check_call", return_value=0) as probe:
            self.assertEqual(REVIEW.verify_image_backports(IMAGE)["sqlite-libs"], catalog)
            self.assertEqual(command.call_args.args[0][-5:], [IMAGE, "--", *files])
            self.assertIn("str(exc) == 'no such cursor'", probe.call_args.args[0][-1])
        for name, digest in files.items():
            wrong = "f" * 64
            with self.subTest(name=name), patch.object(
                REVIEW.subprocess, "check_output", return_value=checksums.replace(digest, wrong)
            ), self.assertRaises(ValueError):
                REVIEW.verify_image_backports(IMAGE)

    def test_sqlite_catalogue_cannot_drop_a_required_runtime_file(self):
        catalog = json.loads(REVIEW.SQLITE.read_bytes())
        del catalog["files"]["/usr/lib/libsqlite3.so.3.55.0"]
        incomplete = self.evidence / "incomplete.json"
        incomplete.write_text(json.dumps(catalog))
        with patch.object(REVIEW, "SQLITE", incomplete), self.assertRaisesRegex(ValueError, "incomplete"):
            REVIEW.verify_image_backports(IMAGE)

    def test_catalogue_cannot_preapprove_a_finding(self):
        key = "CVE-2026-152923"
        catalogue = json.loads(REVIEW.CATALOG.read_bytes())
        finding = catalogue["findings"][key]
        finding["disposition"] = "verified_backport"
        changed = self.evidence / "preapproved.json"
        changed.write_text(json.dumps(catalogue))
        self.write_scan([{
            "vulnerability": {"id": key, "severity": finding["severity"]},
            "artifact": {"name": finding["package"], "version": finding["version"]},
        }])
        with patch.object(REVIEW, "CATALOG", changed), self.assertRaisesRegex(ValueError, "runtime evidence"):
            REVIEW.review_image(IMAGE, self.evidence)

    def test_changed_report_or_image_is_rejected(self):
        self.write_scan([])
        with self.assertRaises(ValueError):
            REVIEW.review_image(IMAGE[:-1] + "b", self.evidence)
        contents = self.vulnerability / "grype.json"
        contents.write_bytes(contents.read_bytes() + b" ")
        with self.assertRaises(ValueError):
            REVIEW.review_image(IMAGE, self.evidence)
