"""Pin the reviewed public records and preserve every preceding review."""

from __future__ import annotations

import copy
import csv
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import privacy_scan
import secrets_scan


# Public metadata was appended after the upstream reviews.
# The source replay and the identity tests must use the same immutable groups.
RECEIPT_ROWS = slice(370, 408)
INVENTORY_ROW = slice(278, 279)


def digest(records):
    canonical = json.dumps(records, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


RCAGENT_REVIEW = json.loads(
    (Path(__file__).resolve().parents[1] / "privacy/rcagent-397-evidence-review-20270103.json").read_bytes()
)


def restored_prior_presidio_rows(rows):
    """Restore only the exact reviewed metadata transition for historical checks."""
    archives = RCAGENT_REVIEW["metadata_reference_replacements"]
    if digest(archives) != "25436f071cbe6f30f7ad9533e680521fed6a24ba87230c027323aa52d4f3fcc6":
        raise AssertionError("Reviewed Presidio metadata transition changed")
    # These complete prefixes pin all 300 records, including their metadata and
    # order. They permit only the original snapshot or the complete 31-row
    # reviewed compaction; partial or unrelated transitions remain failures.
    original = "9fbf8d02c7b38ce479ab24a0f134f9ba397e4a1be5792de992330f56274b1b11"
    compacted = "c7f8fd6850283cbfaf6408279c34b2e9232e93fd1758002be68b98a3334872b6"
    if len(rows) < 300 or digest(rows[:300]) not in (original, compacted):
        raise AssertionError("Unreviewed Presidio registry transition")
    restored = copy.deepcopy(rows)
    for archive in archives:
        restored[archive["index"]] = json.loads(archive["original_record_line"].strip().rstrip(","))
    if digest(restored[:300]) != original:
        raise AssertionError("Retained Presidio metadata did not restore the original records")
    return restored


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
        rows = restored_prior_presidio_rows(rows)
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

    def test_receipt_metadata_does_not_generalise(self):
        rows = json.loads(secrets_scan.TRUSTED_REVIEWED_FINDINGS.read_bytes())["findings"]
        self.assertEqual(
            digest(rows[:368]),
            "3d7c90ae19762b711487548de6e985e8f8049d703d633fb112ec055690c2938e",
        )
        self.assertEqual(
            digest(rows[:RECEIPT_ROWS.start]),
            "51b4849b9d4f2a1d0ced079871d8ad9a8144278b50745729720b5476d8d92b05",
        )
        self.assertEqual(
            digest(rows[RECEIPT_ROWS]),
            "da855b924e5cbca98839340673a628233b5c4c1242530813bbfd6c6a26830b38",
        )
        registered = secrets_scan.load_reviewed_findings()
        for row in rows[RECEIPT_ROWS]:
            identity = tuple(row[k] for k in ("commit", "path", "rule_id", "line", "value_sha256"))
            self.assertIn(identity, registered)
            for i, changed in enumerate(("0" * 40, "other.json", "other-rule", 1, "0" * 64)):
                self.assertNotIn((*identity[:i], changed, *identity[i + 1:]), registered)

    def test_inventory_field_requires_exact_blob_and_span(self):
        rows = json.loads(privacy_scan.TRUSTED_PRIVACY_REVIEWS.read_bytes())["findings"]
        rows = restored_prior_presidio_rows(rows)
        self.assertEqual(
            digest(rows[:273]),
            "6d9c8d43c1d3914620bdbec5f998c707ea48361916b6da444e8e91178bf437e9",
        )
        self.assertEqual(
            digest(rows[:INVENTORY_ROW.start]),
            "01c4b8a153b411a81a23a55c1b76adbd77a6f43639d8a8b4790420ea8ccc788f",
        )
        self.assertEqual(
            digest(rows[INVENTORY_ROW]),
            "9f22d6b9f9c3add4393a7abe9d35fbb39284ced21b30165ec2381fd7fda4164b",
        )
        reviewed = privacy_scan.load_privacy_reviews()
        identity = tuple(rows[INVENTORY_ROW.start][k] for k in (
            "blob", "path", "entity", "line", "start", "end", "value_sha256", "profile",
        ))
        self.assertIn(identity, reviewed)
        self.assertEqual(identity[2:6], ("PHONE_NUMBER", 4, 491, 497))
        for i, changed in enumerate(("0" * 40, "other.csv", "EMAIL_ADDRESS", 5,
                                     490, 498, "0" * 64, "sensitive")):
            self.assertNotIn((*identity[:i], changed, *identity[i + 1:]), reviewed)


    def test_reviewed_metadata_transition_requires_exact_before_and_after(self):
        raw = privacy_scan.TRUSTED_PRIVACY_REVIEWS.read_bytes()
        rows = json.loads(raw)["findings"]

        # Historical full-record checks retain their original expected digests.
        # Only the reviewed metadata transition is restored in a separate view.
        original_rows = copy.deepcopy(rows[:300])
        for archive in RCAGENT_REVIEW["metadata_reference_replacements"]:
            original_rows[archive["index"]] = json.loads(archive["original_record_line"].strip().rstrip(","))
        self.assertEqual(digest(original_rows),
                         "9fbf8d02c7b38ce479ab24a0f134f9ba397e4a1be5792de992330f56274b1b11")
        expected_rows = original_rows + copy.deepcopy(rows[300:])
        with self.subTest(transition="exact reviewed metadata"):
            self.assertTrue(restored_prior_presidio_rows(rows) == expected_rows,
                            "The reviewed transition must restore the complete historical records")
        with self.subTest(transition="original metadata"):
            self.assertTrue(restored_prior_presidio_rows(expected_rows) == expected_rows,
                            "The original historical records must remain unchanged")
        self.assertTrue(rows == json.loads(raw)["findings"],
                        "Restoration must not mutate the live registry")

        cases = []
        for field, value in (
            ("reason", "unreviewed metadata"),
            ("evidence_urls", ["https://example.invalid/unreviewed"]),
            ("start", rows[225]["start"] + 1),
            ("unexpected", True),
        ):
            altered = copy.deepcopy(rows)
            altered[225][field] = value
            cases.append(("changed reviewed row " + field, altered))
        altered = copy.deepcopy(rows)
        altered[224]["reason"] = "unreviewed prior metadata"
        cases.append(("changed row outside the transition", altered))
        altered = copy.deepcopy(rows)
        altered[225], altered[226] = altered[226], altered[225]
        cases.append(("changed identity order", altered))
        altered = copy.deepcopy(rows)
        altered[225] = copy.deepcopy(original_rows[225])
        cases.append(("partial metadata transition", altered))
        cases.append(("missing prior row", copy.deepcopy(rows[1:])))
        for name, altered in cases:
            with self.subTest(transition=name):
                with self.assertRaisesRegex(AssertionError, "Unreviewed Presidio registry transition"):
                    restored_prior_presidio_rows(altered)
        altered_archive = copy.deepcopy(RCAGENT_REVIEW["metadata_reference_replacements"])
        altered_archive[0]["replacementMetadata"]["reason"] = "unreviewed transition"
        with self.subTest(transition="changed retained proof"), patch.dict(
            RCAGENT_REVIEW, {"metadata_reference_replacements": altered_archive}
        ):
            with self.assertRaisesRegex(AssertionError, "Reviewed Presidio metadata transition changed"):
                restored_prior_presidio_rows(rows)


# Optional immutable-source replay. No network checkout or application execution.
# Each row pins the commit, history matches, text reviews, scanned files, skips, advisories.
SOURCES = {
    "atlas-health-policy-anz": ("a7dce641ba206a31a3d7c8127e5d71ffcd9eeb62", 3, 1, 442, 25, 26),
    "dapane": ("4ce8611de68d80b306a27d29db5cbbe536a34659", 36, 54, 2860, 10, 2137),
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
    def verify_source_fields(self, name, read_blob):
        """Derive metadata identities again from public, immutable source objects."""
        records = json.loads(secrets_scan.TRUSTED_REVIEWED_FINDINGS.read_bytes())["findings"]
        if name == "atlas-health-policy-anz":
            for row in records[RECEIPT_ROWS][:3]:
                observed = json.loads(read_blob(row["commit"], row["path"]))["pins"]["authentext"]
                self.assertRegex(observed, "^[a-f0-9]{40}$")
                self.assertEqual(hashlib.sha256(observed.encode()).hexdigest(), row["value_sha256"])
                self.assertIn("https://github.com/edithatogo/authentext/commit/" + observed,
                              row["evidence_urls"])
            span = json.loads(privacy_scan.TRUSTED_PRIVACY_REVIEWS.read_bytes())["findings"][INVENTORY_ROW.start]
            source = read_blob(SOURCES[name][0], span["path"]).decode("utf-8-sig")
            count = list(csv.DictReader(source.splitlines()))[span["line"] - 2]["bytes"]
            self.assertTrue(count.isascii() and count.isdecimal())
            self.assertEqual(source[span["start"]:span["end"]], count)
            self.assertEqual(hashlib.sha256(count.encode()).hexdigest(), span["value_sha256"])
        elif name == "dapane":
            receipts = 0
            source_files = {".github/workflows/privacy-secrets.yml",
                            "benchmarks/static/fixtures/cases/duplicate-json-key.json"}
            for row in records[RECEIPT_ROWS][3:]:
                raw = read_blob(row["commit"], row["path"])
                if row["path"].endswith("/spec.md"):
                    line = raw.splitlines()[row["line"] - 1]
                    self.assertEqual(
                        hashlib.sha256(line).hexdigest(),
                        "afd95d1923b5ad58269490b712729bf29eafbba33b37be08e2d32cb6d0cdbf24",
                    )
                    self.assertIn(b"effective/knowledge", line)
                    self.assertEqual(hashlib.sha256(b"effective/knowledge").hexdigest(), row["value_sha256"])
                    continue
                source = json.loads(raw)["source"]
                self.assertIs(source["clean"], True)
                self.assertRegex(source["sha"], "^[a-f0-9]{40}$")
                line = raw.splitlines()[row["line"] - 1].strip().rstrip(b",")
                field, = json.loads(b"{" + line + b"}")
                self.assertIn(field, source_files)
                actual = hashlib.sha256(read_blob(source["sha"], field)).hexdigest()
                self.assertEqual(actual, source["files"][field])
                self.assertEqual(hashlib.sha256(actual.encode()).hexdigest(), row["value_sha256"])
                receipts += 1
            self.assertEqual(receipts, 34)

    def test_reviewed_sources(self):
        mirrors = Path(os.environ["PUBLIC_PRIVACY_CANARY_ROOT"]).resolve(strict=True)
        binary = os.environ["GITLEAKS_BINARY"]
        recognizers = privacy_scan.build_recognizers()
        for name, (revision, secrets, spans, scanned, skipped, advisory) in SOURCES.items():
            with self.subTest(repository=name), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                source = (mirrors / name).resolve(strict=True)
                self.assertEqual(source.parent, mirrors)

                def git(*args, raw=False):
                    result = subprocess.run(
                        ["git", "-C", str(root), "-c", "protocol.allow=never",
                         "-c", "protocol.file.allow=always", *args],
                        env=secrets_scan.clean_environment(), timeout=120,
                        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=False,
                    )
                    self.assertEqual(result.returncode, 0, "Pinned local source unavailable")
                    return result.stdout if raw else result.stdout.decode().strip()

                git("init", "--quiet", "--initial-branch=review")
                git("fetch", "--quiet", "--no-tags", "--no-recurse-submodules", str(source), revision)
                git("update-ref", "refs/heads/review", revision)
                if name in EXTRA_HISTORY:
                    extra = EXTRA_HISTORY[name]
                    git("fetch", "--quiet", "--no-tags", "--no-recurse-submodules", str(source), extra)
                    git("update-ref", "refs/heads/fixture", extra)
                self.assertEqual(git("rev-parse", "HEAD"), revision)
                self.assertEqual(git("rev-parse", "--is-shallow-repository"), "false")
                if name in ("atlas-health-policy-anz", "dapane"):
                    self.verify_source_fields(
                        name, lambda commit, path: git("cat-file", "blob", f"{commit}:{path}", raw=True)
                    )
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
