"""Regression contract for the F05 same-run build artifact transport."""

import hashlib
import io
import unittest
import zipfile

from scripts.sec21_artifact_transport import verify_transport


class F05TransportTests(unittest.TestCase):
    def setUp(self):
        self.name = "example-1.2.3-py3-none-any.whl"
        self.payload = b"opaque wheel payload"
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as archive:
            archive.writestr(self.name, self.payload)
        self.raw = buf.getvalue()
        self.ctx = {
            "artifact_id": 101,
            "run_id": 202,
            "repository_id": 303,
            "head_sha": "a" * 40,
            "archive_digest": hashlib.sha256(self.raw).hexdigest(),
            "payload_digest": hashlib.sha256(self.payload).hexdigest(),
            "filename": self.name,
            "run_attempt": 2,
        }
        self.meta = {
            "id": 101,
            "name": "f05-build-202-2-" + self.name,
            "digest": "sha256:" + self.ctx["archive_digest"],
            "size_in_bytes": len(self.raw),
            "expired": False,
            "workflow_run": {
                "id": 202, "repository_id": 303,
                "head_repository_id": 303, "head_sha": "a" * 40,
            },
        }

    def test_general_wheel_name_and_same_attempt(self):
        payload, receipt = verify_transport(self.raw, self.meta, **self.ctx)
        self.assertEqual(payload, self.payload)
        self.assertEqual(receipt["payload_filename"], self.name)
        self.assertEqual(receipt["run_attempt"], 2)
        self.assertFalse(receipt["publish_authorized"])
        self.assertFalse(receipt["hosted_attestation_verified"])

    def test_different_attempt_rejected(self):
        self.meta["name"] = "f05-build-202-1-" + self.name
        with self.assertRaises(ValueError):
            verify_transport(self.raw, self.meta, **self.ctx)

    def test_other_head_repository_rejected(self):
        self.meta["workflow_run"]["head_repository_id"] = 304
        with self.assertRaises(ValueError):
            verify_transport(self.raw, self.meta, **self.ctx)

    def test_mismatched_filename_rejected(self):
        self.ctx["filename"] = "other-1.2.3-py3-none-any.whl"
        self.meta["name"] = "f05-build-202-2-" + self.ctx["filename"]
        with self.assertRaises(ValueError):
            verify_transport(self.raw, self.meta, **self.ctx)


if __name__ == "__main__":
    unittest.main()
