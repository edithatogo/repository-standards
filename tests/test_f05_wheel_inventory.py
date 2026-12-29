"""Bounded wheel metadata and canonical SBOM identity parity tests."""

import hashlib
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from scripts.f05_wheel_inventory import SCAN_DIR, check_package_parity, finalize, prepare
from scripts.sec21_artifact_transport import PAYLOAD_FILE

NAME = "example-1.2.3-py3-none-any.whl"
PREFIX = "example-1.2.3.dist-info/"
PURL = "pkg:pypi/example@1.2.3"


def documents(purl=PURL):
    package = {"name": "example", "version": "1.2.3", "purl": purl}
    return [
        {"schema": {"version": "16.0.0"}, "artifacts": [package]},
        {"spdxVersion": "SPDX-2.3", "packages": [
            {"name": "example", "versionInfo": "1.2.3", "externalRefs": [
                {"referenceType": "purl", "referenceLocator": purl},
            ]},
        ]},
        {"bomFormat": "CycloneDX", "components": [{"type": "library", **package}]},
    ]


class WheelInventoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.verified = root / "verified"
        self.verified.mkdir()
        self.scan = root / "scan"
        self.evidence = root / "evidence"
        self.evidence.mkdir()
        self.members = {
            PREFIX + "METADATA": b"Metadata-Version: 2.1\nName: example\nVersion: 1.2.3\n",
            PREFIX + "WHEEL": b"Wheel-Version: 1.0\n",
            PREFIX + "RECORD": b"example.py,,\n",
            "example.py": b"# inert package bytes\n",
        }
        self.write_wheel()

    def write_wheel(self):
        wheel = self.verified / PAYLOAD_FILE
        with zipfile.ZipFile(wheel, "w") as archive:
            for name, raw in self.members.items():
                archive.writestr(name, raw)
        raw = wheel.read_bytes()
        receipt = {
            "status": "transport_verified", "payload_filename": NAME,
            "run_attempt": 1, "payload_sha256": hashlib.sha256(raw).hexdigest(),
            "payload_bytes": len(raw), "publish_authorized": False,
            "write_authorized": False, "hosted_attestation_verified": False,
            "slsa_level_claim": "none",
        }
        (self.verified / "transport-receipt.json").write_text(json.dumps(receipt), encoding="utf-8")

    def write_reports(self):
        for name, doc in zip(
                ("canonical.syft.json", "sbom.spdx.json", "sbom.cyclonedx.json"),
                documents(), strict=True):
            (self.evidence / name).write_text(json.dumps(doc), encoding="utf-8")

    def test_only_metadata_is_extracted(self):
        prepare(self.verified, self.scan)
        self.assertEqual(
            {p.relative_to(self.scan).as_posix() for p in self.scan.rglob("*") if p.is_file()},
            {f"{SCAN_DIR}/{name}" for name in ("METADATA", "WHEEL", "RECORD")},
        )

    def test_missing_metadata_rejected(self):
        del self.members[PREFIX + "METADATA"]
        self.write_wheel()
        with self.assertRaises(ValueError):
            prepare(self.verified, self.scan)

    def test_metadata_identity_mismatch_rejected(self):
        self.members[PREFIX + "METADATA"] = b"Name: other\nVersion: 1.2.3\n"
        self.write_wheel()
        with self.assertRaises(ValueError):
            prepare(self.verified, self.scan)

    def test_changed_payload_rejected(self):
        (self.verified / PAYLOAD_FILE).write_bytes(b"changed")
        with self.assertRaises(ValueError):
            prepare(self.verified, self.scan)

    def test_package_parity(self):
        self.assertEqual(check_package_parity(documents(), ("example", "1.2.3")), PURL)

    def test_empty_inventory_rejected(self):
        docs = documents()
        docs[0]["artifacts"] = []
        with self.assertRaises(ValueError):
            check_package_parity(docs, ("example", "1.2.3"))

    def test_wrong_purl_rejected(self):
        docs = documents()
        docs[1]["packages"][0]["externalRefs"][0]["referenceLocator"] = "pkg:pypi/other@1.2.3"
        with self.assertRaises(ValueError):
            check_package_parity(docs, ("example", "1.2.3"))

    def test_changed_metadata_rejected_after_scan(self):
        prepare(self.verified, self.scan)
        self.write_reports()
        (self.scan / SCAN_DIR / "METADATA").write_bytes(b"changed")
        with self.assertRaises(ValueError):
            finalize(self.verified, self.scan, self.evidence, "a" * 40, "b" * 40, True)

    def test_default_receipt_retains_no_raw_sbom(self):
        prepare(self.verified, self.scan)
        self.write_reports()
        finalize(self.verified, self.scan, self.evidence, "a" * 40, "b" * 40, False)
        receipt = json.loads((self.evidence / "transport-receipt.json").read_text())
        self.assertEqual(receipt["inventory_status"], "format_parity_verified")
        self.assertFalse(receipt["publish_authorized"])
        self.assertFalse(receipt["hosted_attestation_verified"])
        self.assertNotIn("package_purl", receipt)
        self.assertEqual({p.name for p in self.evidence.iterdir()}, {"transport-receipt.json"})


if __name__ == "__main__":
    unittest.main()
