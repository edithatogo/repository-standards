"""SEC-21 public fixture transport contract; no publication or signing authority."""

import hashlib
import io
import unittest
import zipfile

from scripts.sec21_artifact_transport import verify_transport


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class TransportTests(unittest.TestCase):
    def setUp(self):
        self.payload = b"public inert build artifact"
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as archive:
            archive.writestr("sec21_canary-0.1.0-py3-none-any.whl", self.payload)
        self.archive = buf.getvalue()
        self.sha = "1" * 40
        self.meta = {
            "id": 101,
            "digest": "sha256:" + digest(self.archive),
            "size_in_bytes": len(self.archive),
            "expired": False,
            "workflow_run": {"id": 202, "repository_id": 303, "head_sha": self.sha},
        }
        self.context = {
            "artifact_id": 101, "run_id": 202, "repository_id": 303,
            "head_sha": self.sha, "archive_digest": digest(self.archive),
            "payload_digest": digest(self.payload),
        }

    def test_exact_archive_and_payload(self):
        payload, receipt = verify_transport(self.archive, self.meta, **self.context)
        self.assertEqual(payload, self.payload)
        self.assertEqual(receipt["payload_sha256"], digest(self.payload))
        self.assertFalse(receipt["publish_authorized"])
        self.assertFalse(receipt["write_authorized"])

    def test_wrong_artifact_identity(self):
        self.meta["id"] = 102
        with self.assertRaises(ValueError):
            verify_transport(self.archive, self.meta, **self.context)

    def test_wrong_run_identity(self):
        self.meta["workflow_run"]["id"] = 203
        with self.assertRaises(ValueError):
            verify_transport(self.archive, self.meta, **self.context)

    def test_wrong_repository_identity(self):
        self.meta["workflow_run"]["repository_id"] = 304
        with self.assertRaises(ValueError):
            verify_transport(self.archive, self.meta, **self.context)

    def test_wrong_source_identity(self):
        self.meta["workflow_run"]["head_sha"] = "2" * 40
        with self.assertRaises(ValueError):
            verify_transport(self.archive, self.meta, **self.context)

    def test_expired_artifact(self):
        self.meta["expired"] = True
        with self.assertRaises(ValueError):
            verify_transport(self.archive, self.meta, **self.context)

    def test_modified_archive(self):
        with self.assertRaises(ValueError):
            verify_transport(self.archive + b"changed", self.meta, **self.context)

    def test_wrong_payload(self):
        self.context["payload_digest"] = "2" * 64
        with self.assertRaises(ValueError):
            verify_transport(self.archive, self.meta, **self.context)

    def test_extra_archive_member(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as archive:
            archive.writestr("sec21_canary-0.1.0-py3-none-any.whl", self.payload)
            archive.writestr("unexpected.txt", b"extra")
        raw = buf.getvalue()
        self.meta["size_in_bytes"] = len(raw)
        self.meta["digest"] = "sha256:" + digest(raw)
        self.context["archive_digest"] = digest(raw)
        with self.assertRaises(ValueError):
            verify_transport(raw, self.meta, **self.context)


if __name__ == "__main__":
    unittest.main()
