"""Exact Digital Equity historical nonsecrets; no detector or coverage change."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import secrets_scan as scanner
from test_secrets_scan import EXPECTED_REVIEW_REGISTRY_BYTES, GITLEAKS_BINARY

SOURCE = "d550f352435fca5fd7614a823660be37f7aa496b"
PRODUCER = "cde1264b18dcac210b2325ede9e5531349e01285"
PRIOR_COUNT = 311
PRIOR_DIGEST = "225a762bda9f2f2b2443080eec442a6d225a59c290ef964f0c7c11a50363b1d1"
RULE = "generic-api-key"
KNOWN = [
    [
        "057992ba06b41c29bcd88e69f1c77a0bb5e2a048",
        "conductor/verification/track-06-archive-relocation.json",
        81,
        "c26be40e27f95606b385183ec848bc14fda0f0f58ee79b5155f41545e916080f",
    ],
    [
        "057992ba06b41c29bcd88e69f1c77a0bb5e2a048",
        "conductor/verification/track-06-archive-review.json",
        91,
        "a819c9928a2e2c0f6dd901a5a999d4a48df7b1156eb86733edc99ddf5e2e6570",
    ],
    [
        "057992ba06b41c29bcd88e69f1c77a0bb5e2a048",
        "conductor/verification/track-06-archive/final-native-build.json",
        52,
        "a819c9928a2e2c0f6dd901a5a999d4a48df7b1156eb86733edc99ddf5e2e6570",
    ],
    [
        "05b74ae459bf91e0913104fa2a4452b5f6bbde6b",
        "conductor/verification/track-03/p4-six-scenario-report.json",
        136,
        "61635849ef3fa303067b65563ae636dfa1af193f30e4fecfd555eac0ec54a928",
    ],
    [
        "05b74ae459bf91e0913104fa2a4452b5f6bbde6b",
        "conductor/verification/track-03/p4-six-scenario-report.json",
        148,
        "61635849ef3fa303067b65563ae636dfa1af193f30e4fecfd555eac0ec54a928",
    ],
    [
        "05b74ae459bf91e0913104fa2a4452b5f6bbde6b",
        "conductor/verification/track-03/p4-six-scenario-report.json",
        160,
        "61635849ef3fa303067b65563ae636dfa1af193f30e4fecfd555eac0ec54a928",
    ],
    [
        "05b74ae459bf91e0913104fa2a4452b5f6bbde6b",
        "conductor/verification/track-03/p4-six-scenario-report.json",
        172,
        "61635849ef3fa303067b65563ae636dfa1af193f30e4fecfd555eac0ec54a928",
    ],
    [
        "05b74ae459bf91e0913104fa2a4452b5f6bbde6b",
        "conductor/verification/track-03/p4-six-scenario-report.json",
        184,
        "40ad6250f7370887100fa3323f506c86b65a0cd389af850cda92e056030902ae",
    ],
    [
        "05b74ae459bf91e0913104fa2a4452b5f6bbde6b",
        "conductor/verification/track-03/p4-six-scenario-report.json",
        196,
        "61635849ef3fa303067b65563ae636dfa1af193f30e4fecfd555eac0ec54a928",
    ],
    [
        "072fd1e3bd59886978f8da4b3ece16215784289d",
        "conductor/verification/track-04-archive-preserved-receipts.json",
        69,
        "c26be40e27f95606b385183ec848bc14fda0f0f58ee79b5155f41545e916080f",
    ],
    [
        "12db9fae7305588ffb102bf74f42be0785b167bb",
        "conductor/verification/track-02-archive-preserved-receipts.json",
        51,
        "c26be40e27f95606b385183ec848bc14fda0f0f58ee79b5155f41545e916080f",
    ],
    [
        "12db9fae7305588ffb102bf74f42be0785b167bb",
        "conductor/verification/track-02-archive-review.json",
        19,
        "43f08fd8bc543a7df3b346210ebe735482bd906d81a4277f810525fce284ad8e",
    ],
    [
        "3ac3af4ad511d5cbf9f74ea476dd7cc807cf4293",
        "conductor/verification/track-02/p3-access.json",
        74,
        "43f08fd8bc543a7df3b346210ebe735482bd906d81a4277f810525fce284ad8e",
    ],
    [
        "49102d9c25347ca7d5d9bd13d27a5ea551378c74",
        "conductor/sources.md",
        447,
        "40f19a42aaaf227c3d3044914d85186c56776894aa2f179314effc8c34157677",
    ],
    [
        "49102d9c25347ca7d5d9bd13d27a5ea551378c74",
        "conductor/verification/track-02-completion.json",
        301,
        "1e293a88d7120c4869168603f0ba0587343226acafaea02fc7a573e6289fe973",
    ],
    [
        "49102d9c25347ca7d5d9bd13d27a5ea551378c74",
        "conductor/verification/track-02-completion.json",
        48,
        "43f08fd8bc543a7df3b346210ebe735482bd906d81a4277f810525fce284ad8e",
    ],
    [
        "5454f4c2f8efc1eaaa568ed8a746071e91753fbf",
        "conductor/verification/track-02-archive-preserved-receipts.json",
        51,
        "c26be40e27f95606b385183ec848bc14fda0f0f58ee79b5155f41545e916080f",
    ],
    [
        "5454f4c2f8efc1eaaa568ed8a746071e91753fbf",
        "conductor/verification/track-02-archive-review.json",
        19,
        "43f08fd8bc543a7df3b346210ebe735482bd906d81a4277f810525fce284ad8e",
    ],
    [
        "64413f5570cf378685ca9627865793d77eb84e43",
        "conductor/verification/track-02/p3-access.json",
        74,
        "43f08fd8bc543a7df3b346210ebe735482bd906d81a4277f810525fce284ad8e",
    ],
    [
        "6decac326a1e4f53e3c8ac44eb1bfec36ee52f83",
        "conductor/verification/track-05-archive-relocation.json",
        79,
        "c26be40e27f95606b385183ec848bc14fda0f0f58ee79b5155f41545e916080f",
    ],
    [
        "943a5afd40558938e9466f4477eeb5b5af584617",
        "conductor/verification/track-04-archive-preserved-receipts.json",
        69,
        "c26be40e27f95606b385183ec848bc14fda0f0f58ee79b5155f41545e916080f",
    ],
    [
        "99d620e0a4430bffbb997f179d24812c83950f66",
        "conductor/verification/track-06-archive-relocation.json",
        81,
        "c26be40e27f95606b385183ec848bc14fda0f0f58ee79b5155f41545e916080f",
    ],
    [
        "99d620e0a4430bffbb997f179d24812c83950f66",
        "conductor/verification/track-06-archive-review.json",
        91,
        "a819c9928a2e2c0f6dd901a5a999d4a48df7b1156eb86733edc99ddf5e2e6570",
    ],
    [
        "99d620e0a4430bffbb997f179d24812c83950f66",
        "conductor/verification/track-06-archive/final-native-build.json",
        52,
        "a819c9928a2e2c0f6dd901a5a999d4a48df7b1156eb86733edc99ddf5e2e6570",
    ],
    [
        "ad717cebaa5348c7cd5b5e68da942839de62c6ec",
        "conductor/verification/track-03/p4-six-scenario-report.json",
        136,
        "61635849ef3fa303067b65563ae636dfa1af193f30e4fecfd555eac0ec54a928",
    ],
    [
        "ad717cebaa5348c7cd5b5e68da942839de62c6ec",
        "conductor/verification/track-03/p4-six-scenario-report.json",
        148,
        "61635849ef3fa303067b65563ae636dfa1af193f30e4fecfd555eac0ec54a928",
    ],
    [
        "ad717cebaa5348c7cd5b5e68da942839de62c6ec",
        "conductor/verification/track-03/p4-six-scenario-report.json",
        160,
        "61635849ef3fa303067b65563ae636dfa1af193f30e4fecfd555eac0ec54a928",
    ],
    [
        "ad717cebaa5348c7cd5b5e68da942839de62c6ec",
        "conductor/verification/track-03/p4-six-scenario-report.json",
        172,
        "61635849ef3fa303067b65563ae636dfa1af193f30e4fecfd555eac0ec54a928",
    ],
    [
        "ad717cebaa5348c7cd5b5e68da942839de62c6ec",
        "conductor/verification/track-03/p4-six-scenario-report.json",
        184,
        "40ad6250f7370887100fa3323f506c86b65a0cd389af850cda92e056030902ae",
    ],
    [
        "ad717cebaa5348c7cd5b5e68da942839de62c6ec",
        "conductor/verification/track-03/p4-six-scenario-report.json",
        196,
        "61635849ef3fa303067b65563ae636dfa1af193f30e4fecfd555eac0ec54a928",
    ],
    [
        "c1f314e5e5bf31e56919ece8b37998c934497ec2",
        "conductor/sources.md",
        447,
        "40f19a42aaaf227c3d3044914d85186c56776894aa2f179314effc8c34157677",
    ],
    [
        "c1f314e5e5bf31e56919ece8b37998c934497ec2",
        "conductor/verification/track-02-completion.json",
        301,
        "1e293a88d7120c4869168603f0ba0587343226acafaea02fc7a573e6289fe973",
    ],
    [
        "c1f314e5e5bf31e56919ece8b37998c934497ec2",
        "conductor/verification/track-02-completion.json",
        48,
        "43f08fd8bc543a7df3b346210ebe735482bd906d81a4277f810525fce284ad8e",
    ],
    [
        "d02cfe16b07a6282d2a180627e0699b93943b995",
        "conductor/sources.json",
        534,
        "0671afb1a597a9f6fc9225a30867e0de2179738152b8b3bc9654e062629dc866",
    ],
    [
        "d02cfe16b07a6282d2a180627e0699b93943b995",
        "conductor/tracks/track_06_intervention_outcomes_20261214/spec.md",
        102,
        "ddc423a8cc3c3beef057742ff684722d4e10f2798015ff262bbf35de4346fc82",
    ],
    [
        "f405d9e94a443c24073ab6ce3552acd4b45be931",
        "conductor/verification/track-05-archive-relocation.json",
        79,
        "c26be40e27f95606b385183ec848bc14fda0f0f58ee79b5155f41545e916080f",
    ],
]
EXPECTED = {(commit, path, RULE, line, digest) for commit, path, line, digest in KNOWN}


def historical_merge_copies(records):
    """Pair a test-only historical review list with its applicable copy records."""
    fields = ("commit", "path", "rule_id", "line", "value_sha256")
    identities = {tuple(row[field] for field in fields) for row in records}
    registry = json.loads(scanner.TRUSTED_MERGE_COPIES.read_bytes())
    registry["copies"] = [
        row
        for row in registry["copies"]
        if tuple(row["origin"][field] for field in fields) in identities
    ]
    return registry


class DigitalEquityHistoryRegistryTests(unittest.TestCase):
    def test_historical_fixture_requires_consistent_copy_origins(self):
        records = json.loads(scanner.TRUSTED_REVIEWED_FINDINGS.read_bytes())["findings"]
        current_copies = scanner.load_reviewed_merge_copies(scanner.load_reviewed_findings())
        with tempfile.TemporaryDirectory(prefix="digitalequity-prior-registry-") as directory:
            old = Path(directory) / "reviewed-findings.json"
            old.write_text(json.dumps({"schema_version": 1, "findings": records[:PRIOR_COUNT]}))
            old.chmod(0o600)
            copies = Path(directory) / "reviewed-merge-copies.json"
            copies.write_text(json.dumps(historical_merge_copies(records[:PRIOR_COUNT])))
            copies.chmod(0o600)
            with patch.object(scanner, "TRUSTED_REVIEWED_FINDINGS", old):
                reviewed = scanner.load_reviewed_findings()
                self.assertTrue(any(row[0] not in reviewed for row in current_copies))
                with self.assertRaisesRegex(scanner.ScanError, "invalid_reviewed_merge_copies"):
                    scanner.load_reviewed_merge_copies(reviewed)
                with patch.object(scanner, "TRUSTED_MERGE_COPIES", copies):
                    self.assertEqual(
                        scanner.load_reviewed_merge_copies(reviewed),
                        {row for row in current_copies if row[0] in reviewed},
                    )

    def test_prior_records_order_values_and_existing_bound_are_preserved(self):
        records = json.loads(scanner.TRUSTED_REVIEWED_FINDINGS.read_bytes())["findings"]
        prefix = json.dumps(
            records[:PRIOR_COUNT],
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
        )
        self.assertEqual(hashlib.sha256(prefix.encode()).hexdigest(), PRIOR_DIGEST)
        self.assertGreaterEqual(len(records), PRIOR_COUNT + len(EXPECTED))
        selected = {
            row
            for row in scanner.load_reviewed_findings()
            if row[0] in {entry[0] for entry in EXPECTED}
        }
        self.assertEqual(selected, EXPECTED)
        self.assertEqual(scanner.MAX_REVIEW_REGISTRY_BYTES, EXPECTED_REVIEW_REGISTRY_BYTES)
        self.assertLessEqual(
            scanner.TRUSTED_REVIEWED_FINDINGS.stat().st_size, EXPECTED_REVIEW_REGISTRY_BYTES
        )

    def test_external_payload_limits_remain_in_each_relevant_review(self):
        fingerprints = {
            "61635849ef3fa303067b65563ae636dfa1af193f30e4fecfd555eac0ec54a928",
            "40ad6250f7370887100fa3323f506c86b65a0cd389af850cda92e056030902ae",
            "1e293a88d7120c4869168603f0ba0587343226acafaea02fc7a573e6289fe973",
        }
        records = json.loads(scanner.TRUSTED_REVIEWED_FINDINGS.read_bytes())["findings"]
        selected = [
            row
            for row in records
            if row["value_sha256"] in fingerprints
            and (
                row["commit"],
                row["path"],
                row["rule_id"],
                row["line"],
                row["value_sha256"],
            )
            in EXPECTED
        ]
        self.assertEqual(len(selected), 14)
        for row in selected:
            self.assertIn("unavailable", row["reason"])
            self.assertIn("only", row["reason"])


@unittest.skipUnless(
    os.environ.get("DIGITAL_EQUITY_HISTORY_ROOT"),
    "Exact Digital Equity history source was not requested",
)
class DigitalEquityHistoryNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not GITLEAKS_BINARY:
            raise AssertionError("Requested source canary requires native Gitleaks")
        source = Path(os.environ["DIGITAL_EQUITY_HISTORY_ROOT"]).resolve()
        if not source.is_dir():
            raise AssertionError(
                "Requested source canary requires an available source checkout"
            )
        cls.temporary = tempfile.TemporaryDirectory(
            prefix="digitalequity-history-canary-"
        )
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.root = Path(cls.temporary.name) / "source"
        cls.root.mkdir()

        def git(*args):
            result = subprocess.run(
                ["git", "-C", str(cls.root), *args],
                env=scanner.clean_environment(),
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                timeout=120,
                check=False,
            )
            if result.returncode:
                raise AssertionError("Immutable source preparation failed")
            return result.stdout.decode().strip()

        git("init", "--quiet")
        git(
            "fetch",
            "--quiet",
            "--no-tags",
            "--no-recurse-submodules",
            str(source),
            SOURCE,
        )
        git("checkout", "--quiet", "--detach", SOURCE)
        if (
            git("rev-parse", "HEAD") != SOURCE
            or git("rev-parse", "--is-shallow-repository") != "false"
        ):
            raise AssertionError("Immutable complete-history source identity failed")
        cls.records = json.loads(scanner.TRUSTED_REVIEWED_FINDINGS.read_bytes())[
            "findings"
        ]
        old = Path(cls.temporary.name) / "prior-reviewed-findings.json"
        old.write_text(
            json.dumps({"schema_version": 1, "findings": cls.records[:PRIOR_COUNT]})
        )
        old.chmod(0o600)
        old_copies = Path(cls.temporary.name) / "prior-reviewed-merge-copies.json"
        old_copies.write_text(json.dumps(historical_merge_copies(cls.records[:PRIOR_COUNT])))
        old_copies.chmod(0o600)
        cls.observed = []
        original = scanner.is_reviewed_nonsecret

        def observe(finding, reviewed, *, enabled):
            identity = scanner.finding_identity(finding)
            if identity in EXPECTED:
                cls.observed.append(dict(finding))
            return original(finding, reviewed, enabled=enabled)

        with (
            patch.object(scanner, "TRUSTED_REVIEWED_FINDINGS", old),
            patch.object(scanner, "TRUSTED_MERGE_COPIES", old_copies),
            patch.object(scanner, "is_reviewed_nonsecret", observe),
        ):
            cls.old_code, cls.old_summary = scanner.scan(
                cls.root, head=SOURCE, full_history=True, binary=GITLEAKS_BINARY
            )

    def test_unchanged_native_detection_reproduces_all_36_exact_identities(self):
        observed = [scanner.finding_identity(row) for row in self.observed]
        self.assertEqual(len(observed), 36)
        self.assertEqual(set(observed), EXPECTED)
        self.assertEqual(
            (
                self.old_code,
                self.old_summary["detected_finding_count"],
                self.old_summary["reviewed_nonsecret_count"],
                self.old_summary["finding_count"],
            ),
            (1, 40, 4, 36),
        )

    def test_candidate_reviews_only_the_exact_native_history_matches(self):
        code, summary = scanner.scan(
            self.root, head=SOURCE, full_history=True, binary=GITLEAKS_BINARY
        )
        self.assertEqual(
            (
                code,
                summary["detected_finding_count"],
                summary["reviewed_nonsecret_count"],
                summary["finding_count"],
            ),
            (0, 40, 40, 0),
        )
        self.assertEqual(summary["mode"], "full_history")

    def test_every_production_coordinate_mismatch_and_staged_scope_still_block(self):
        reviewed = scanner.load_reviewed_findings()
        self.assertEqual(len(self.observed), 36)
        for finding in self.observed:
            self.assertTrue(
                scanner.is_reviewed_nonsecret(finding, reviewed, enabled=True)
            )
            self.assertFalse(
                scanner.is_reviewed_nonsecret(finding, reviewed, enabled=False)
            )
            alternatives = {
                "Commit": "7" * 40,
                "File": "other/" + finding["File"],
                "RuleID": finding["RuleID"] + "-different",
                "StartLine": finding["StartLine"] + 1,
                "Secret": finding["Secret"] + "-synthetic-neighbor",
            }
            for key, replacement in alternatives.items():
                changed = dict(finding)
                changed[key] = replacement
                self.assertFalse(
                    scanner.is_reviewed_nonsecret(changed, reviewed, enabled=True),
                    "A different immutable finding must remain blocking",
                )

    def test_source_and_receipt_checksums_reproduce_from_original_git_bytes(self):
        checks = (
            (
                "4a8ad0cbb89759b4746960a214b88716d78be190",
                "src/care_access.rs",
                55595,
                "a819c9928a2e2c0f6dd901a5a999d4a48df7b1156eb86733edc99ddf5e2e6570",
            ),
            (
                "64413f5570cf378685ca9627865793d77eb84e43",
                "src/care_access.rs",
                54489,
                "43f08fd8bc543a7df3b346210ebe735482bd906d81a4277f810525fce284ad8e",
            ),
            (
                SOURCE,
                "conductor/verification/track-02/p3-access.json",
                4413,
                "c26be40e27f95606b385183ec848bc14fda0f0f58ee79b5155f41545e916080f",
            ),
        )
        for revision, path, size, fingerprint in checks:
            raw = scanner.git_bytes(self.root, "show", revision + ":" + path)
            self.assertEqual(len(raw), size)
            checksum = hashlib.sha256(raw).hexdigest()
            self.assertEqual(hashlib.sha256(checksum.encode()).hexdigest(), fingerprint)


if __name__ == "__main__":
    unittest.main()
