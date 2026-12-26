"""Pin the reviewed public records and preserve every preceding review."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

import privacy_scan
import secrets_scan


def digest(records):
    canonical = json.dumps(records, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


class PublicReviewTests(unittest.TestCase):
    def test_exact_historical_fixture_records(self):
        registry = secrets_scan.TRUSTED_REVIEWED_FINDINGS
        rows = json.loads(registry.read_bytes())["findings"]
        self.assertEqual(
            digest(rows[:349]),
            "6d91b770fe4bdf64c65a0af356f0ad34a9eb347a27b5818eb002f63aa3df49bb",
        )
        self.assertEqual(
            digest(rows[349:366]),
            "3b51bf01b2743d50153c3b51f379147d7f662be722e3d90a2deb0ef4fff1c399",
        )
        reviewed = secrets_scan.load_reviewed_findings()
        for row in rows[349:366]:
            identity = tuple(row[k] for k in ("commit", "path", "rule_id", "line", "value_sha256"))
            self.assertIn(identity, reviewed)
            self.assertNotIn((*identity[:-1], "0" * 64), reviewed)

    def test_exact_numerical_nonidentifier_records(self):
        registry = privacy_scan.TRUSTED_PRIVACY_REVIEWS
        rows = json.loads(registry.read_bytes())["findings"]
        self.assertEqual(
            digest(rows[:264]),
            "ec999c8710c4f17367a0b266de8fd17a39a58094a452ed0a57481ebc07ea9727",
        )
        self.assertEqual(
            digest(rows[264:273]),
            "1ce6f2d969951e7f2997d5caa4b54376ec4429457b8a1b94c22457630de9a57d",
        )
        reviewed = privacy_scan.load_privacy_reviews()
        for row in rows[264:273]:
            identity = tuple(row[k] for k in (
                "blob", "path", "entity", "line", "start", "end", "value_sha256", "profile",
            ))
            self.assertEqual(identity[-1], "repository")
            self.assertIn(identity, reviewed)
            self.assertNotIn((*identity[:-1], "sensitive"), reviewed)
            self.assertNotIn(("0" * 40, *identity[1:]), reviewed)


# Optional immutable-source replay. No network checkout or application execution.
# Each row pins the commit, history matches, text reviews, scanned files, skips, advisories.
SOURCES = {
    "glkvm-8021x": ("ee29ffbb89b9eb6d85db760fcf0be51c4dc5358a", 1, 0, 29, 1, 3),
    "populate": ("88024d12691a0284a912bd4aef2b55e8ba138593", 4, 0, 71, 0, 1),
    "substack-cli-ts": ("3f4bed6a3e8096b6f0998dac7ded88bd799993f1", 2, 0, 1058, 4, 74),
    "fyi-cli": ("544c17a85c7a604db8028e54783f7f7133befb08", 3, 1, 1181, 57, 142),
    "nlp-policy-nz": ("53ce605df9e22a9db0ebc71ddee9fa16b4f6a7d5", 7, 4, 1815, 11, 105),
    "foi-process": ("2187ea172ac1f2ee031780dec7d8470011d1afae", 0, 1, 382, 1, 10),
    "mars": ("dfc8a8c0139c00a55296e2994e97d1b1a029b202", 0, 3, 749, 4, 36),
}


# The rejection test was reachable from a second public branch, outside main.
EXTRA_HISTORY = {"fyi-cli": "69a32f518aff2b8c26cfbd97387654219840f5f9"}


@unittest.skipUnless(os.environ.get("PUBLIC_PRIVACY_CANARY_ROOT"), "Local source mirrors not supplied")
class NativePublicReviewTests(unittest.TestCase):
    def test_reviewed_sources(self):
        mirrors = Path(os.environ["PUBLIC_PRIVACY_CANARY_ROOT"]).resolve(strict=True)
        binary = os.environ["GITLEAKS_BINARY"]
        recognizers = privacy_scan.build_recognizers()
        for name, (revision, secrets, spans, scanned, skipped, advisory) in SOURCES.items():
            with self.subTest(repository=name), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                source = (mirrors / name).resolve(strict=True)
                self.assertEqual(source.parent, mirrors)

                def git(*args):
                    result = subprocess.run(
                        ["git", "-C", str(root), "-c", "protocol.allow=never",
                         "-c", "protocol.file.allow=always", *args],
                        env=secrets_scan.clean_environment(), timeout=120,
                        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=False,
                    )
                    self.assertEqual(result.returncode, 0, "Pinned local source unavailable")
                    return result.stdout.decode().strip()

                git("init", "--quiet", "--initial-branch=review")
                git("fetch", "--quiet", "--no-tags", "--no-recurse-submodules", str(source), revision)
                git("update-ref", "refs/heads/review", revision)
                if name in EXTRA_HISTORY:
                    extra = EXTRA_HISTORY[name]
                    git("fetch", "--quiet", "--no-tags", "--no-recurse-submodules", str(source), extra)
                    git("update-ref", "refs/heads/fixture", extra)
                self.assertEqual(git("rev-parse", "HEAD"), revision)
                self.assertEqual(git("rev-parse", "--is-shallow-repository"), "false")
                code, history = secrets_scan.scan(root, binary=binary, full_history=True)
                self.assertEqual(code, 0)
                self.assertEqual(history["detected_finding_count"], secrets)
                self.assertEqual(history["reviewed_nonsecret_count"], secrets)
                self.assertEqual(history["finding_count"], 0)
                text = privacy_scan.scan_repository(root, recognizers=recognizers)
                self.assertEqual(text["reviewed_nonidentifier_count"], spans)
                self.assertEqual(text["blocking_findings"], 0)
                self.assertEqual(text["advisory_findings"], advisory)
                self.assertEqual(text["files_selected"], scanned + skipped)
                self.assertEqual(text["files_scanned"], scanned)
                self.assertEqual(text["skipped_count"], skipped)
