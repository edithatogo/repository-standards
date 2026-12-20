"""Exact SearchRight reviews with regenerated, intrinsically synthetic inputs."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import privacy_scan
import secrets_scan

FIXTURE_PATH = "third_party/noyalib/benches/fixtures/large_list.yaml"
FIXTURE_BLOB = "55e440fa75445fa0886faef13cb14a052aec4f14"
SECRET_IDENTITIES = {
    (
        "dc029032ae057f9ef60abfadf47ba900eb0a32a0",
        "requirements/rust-tools.json",
        "generic-api-key",
        101,
        "1ca1a8939e4fb503b8e18010238319e707c94b9fd3da48ca4b276626e0fcf979",
    ),
    (
        "fe0a7daaf67539a54af9a16c68f1e3e284b16118",
        "scripts/check_redaction_policy.py",
        "generic-api-key",
        28,
        "84097f9c20fdda8f370487b2c80c665d3f9ec6748645698815d8cb10e1568b02",
    ),
    (
        "cc288fe52baff18f3eda0e87c41ec270acae3bef",
        "scripts/review_bundle.py",
        "generic-api-key",
        380,
        "9f9f5111f7b27a781f1f1ddde5ebc2dd2b796bfc7365c9c28b548e564176929f",
    ),
    (
        "b6f14a5fb35ec5bbc7a158248b5d495b980c4b6a",
        "tests/test_institutional_governance_privacy_collaboration.py",
        "generic-api-key",
        110,
        "84097f9c20fdda8f370487b2c80c665d3f9ec6748645698815d8cb10e1568b02",
    ),
}
HAS_PRESIDIO = importlib.util.find_spec("presidio_analyzer") is not None
GITLEAKS_BINARY = os.environ.get("GITLEAKS_BINARY") or shutil.which("gitleaks")


def synthetic_benchmark() -> str:
    """Regenerate the complete 500-row public parser fixture, with no input data."""
    records = []
    for index in range(500):
        cents = index * 314
        records.append(
            f"- id: {index}\n"
            f"  name: item_{index}\n"
            f"  value: {cents // 100}.{cents % 100:02d}\n"
            f"  active: {'true' if index % 2 == 0 else 'false'}\n"
        )
    return "".join(records)


def benchmark_identities() -> set[tuple]:
    """Bind independently verified complete decimal cells to their source offsets."""
    expected = set()
    offset = 0
    for number, line in enumerate(synthetic_benchmark().splitlines(keepends=True), 1):
        if number in range(1663, 1784, 4):
            value = line.removeprefix("  value: ").removesuffix("\n")
            start = offset + len("  value: ")
            expected.add(
                (
                    FIXTURE_BLOB,
                    FIXTURE_PATH,
                    "PHONE_NUMBER",
                    number,
                    start,
                    start + len(value),
                    hashlib.sha256(value.encode()).hexdigest(),
                    "repository",
                )
            )
        offset += len(line)
    return expected


class SearchRightRegistryTests(unittest.TestCase):
    def test_only_the_four_verified_historical_secret_identities_are_present(
        self,
    ) -> None:
        commits = {entry[0] for entry in SECRET_IDENTITIES}
        found = {
            entry
            for entry in secrets_scan.load_reviewed_findings()
            if entry[0] in commits
        }
        self.assertEqual(found, SECRET_IDENTITIES)

    def test_all_31_numeric_reviews_bind_the_regenerated_source_blob(self) -> None:
        raw = synthetic_benchmark().encode()
        blob = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
        self.assertEqual(blob, FIXTURE_BLOB)
        expected = benchmark_identities()
        self.assertEqual(len(expected), 31)
        found = {
            entry
            for entry in privacy_scan.load_privacy_reviews()
            if entry[0] == FIXTURE_BLOB or entry[1] == FIXTURE_PATH
        }
        self.assertEqual(found, expected)


class TemporaryRepository(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="searchright-review-")
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.root = self.directory / "repo"
        self.root.mkdir()
        self.git("init", "--quiet")
        self.git("config", "user.name", "Synthetic Review Fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("config", "commit.gpgSign", "false")
        self.git("commit", "--allow-empty", "--quiet", "-m", "Empty fixture")
        self.base = self.git("rev-parse", "HEAD")

    def git(self, *arguments: str) -> str:
        result = subprocess.run(
            ["git", "-c", "core.hooksPath=/dev/null", "-C", str(self.root), *arguments],
            capture_output=True,
            check=True,
            text=True,
            env={
                **os.environ,
                "GIT_CONFIG_GLOBAL": os.devnull,
                "GIT_CONFIG_NOSYSTEM": "1",
            },
        )
        return result.stdout.strip()

    def put(self, path: str, text: str) -> None:
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        self.git("add", "--", path)

    def commit(self) -> str:
        self.git("commit", "--quiet", "-m", "Synthetic scanner fixture")
        return self.git("rev-parse", "HEAD")


@unittest.skipUnless(HAS_PRESIDIO, "install the isolated Presidio tooling requirements")
class SearchRightPresidioTests(TemporaryRepository):
    def setUp(self) -> None:
        super().setUp()
        self.put(FIXTURE_PATH, synthetic_benchmark())
        self.commit()
        self.assertEqual(self.git("rev-parse", "HEAD:" + FIXTURE_PATH), FIXTURE_BLOB)
        self.recognizers = privacy_scan.build_recognizers()
        self.registry = self.directory / "privacy-reviews.json"

    def scan_with(self, records: list[dict], **kwargs: object) -> dict:
        self.registry.write_text(
            json.dumps({"schema_version": 1, "findings": records}), encoding="utf-8"
        )
        with patch.object(privacy_scan, "TRUSTED_PRIVACY_REVIEWS", self.registry):
            return privacy_scan.scan_repository(
                self.root, recognizers=self.recognizers, **kwargs
            )

    def records(self) -> list[dict]:
        return [
            entry
            for entry in json.loads(
                privacy_scan.TRUSTED_PRIVACY_REVIEWS.read_text(encoding="utf-8")
            )["findings"]
            if entry["blob"] == FIXTURE_BLOB
        ]

    def assert_counts(self, report: dict, reviewed: int, blocking: int) -> None:
        self.assertEqual(
            (report["reviewed_nonidentifier_count"], report["blocking_findings"]),
            (reviewed, blocking),
        )
        self.assertEqual(report["skipped_count"], 0)

    def test_real_recognizers_admit_only_all_31_exact_numeric_spans(self) -> None:
        self.assert_counts(self.scan_with([]), 0, 31)
        report = privacy_scan.scan_repository(self.root, recognizers=self.recognizers)
        self.assert_counts(report, 31, 0)
        self.assertEqual(
            {
                item["line"]
                for item in report["findings"]
                if item["severity"] == "reviewed_nonidentifier"
            },
            set(range(1663, 1784, 4)),
        )

    def test_every_identity_mismatch_keeps_the_actual_span_blocking(self) -> None:
        records = self.records()
        self.assertEqual(len(records), 31)
        for field, replacement in (
            ("blob", "f" * 40),
            ("path", "data/other.yaml"),
            ("entity", "AU_TFN"),
            ("line", records[0]["line"] + 1),
            ("start", records[0]["start"] + 1),
            ("end", records[0]["end"] + 1),
            ("value_sha256", "0" * 64),
        ):
            with self.subTest(field=field):
                changed = [dict(entry) for entry in records]
                changed[0][field] = replacement
                self.assert_counts(self.scan_with(changed), 30, 1)

    def test_sensitive_and_staged_scans_do_not_use_numeric_reviews(self) -> None:
        report = privacy_scan.scan_repository(
            self.root, profile="sensitive", recognizers=self.recognizers
        )
        self.assert_counts(report, 0, 31)
        self.git("reset", "--soft", self.base)
        self.assertEqual(self.git("rev-parse", ":" + FIXTURE_PATH), FIXTURE_BLOB)
        report = privacy_scan.scan_repository(
            self.root, staged=True, recognizers=self.recognizers
        )
        self.assert_counts(report, 0, 31)

    def test_new_phone_and_changed_blob_remain_blocking(self) -> None:
        # ACMA's reserved fictional number, generated only in this temporary repo.
        phone = "+61 " + "491 " + "570 " + "006"
        self.put("data/neighbor.txt", "Phone: " + phone + "\n")
        self.commit()
        report = privacy_scan.scan_repository(self.root, recognizers=self.recognizers)
        self.assert_counts(report, 31, 1)
        self.assertNotIn(phone, json.dumps(report))
        self.put(FIXTURE_PATH, synthetic_benchmark() + "\n")
        self.commit()
        report = privacy_scan.scan_repository(self.root, recognizers=self.recognizers)
        self.assert_counts(report, 0, 32)


@unittest.skipUnless(
    GITLEAKS_BINARY, "Verified Gitleaks binary not available; set GITLEAKS_BINARY"
)
class SearchRightGitleaksTests(TemporaryRepository):
    def setUp(self) -> None:
        super().setUp()
        self.merge_registry = self.directory / "reviewed-merge-copies.json"
        self.merge_registry.write_text(
            '{"schema_version": 1, "copies": []}\n', encoding="utf-8"
        )
        self.enterContext(
            patch.object(secrets_scan, "TRUSTED_MERGE_COPIES", self.merge_registry)
        )

    def test_fixture_and_toolchain_shapes_keep_exact_history_boundaries(self) -> None:
        # Invented values are stable across Git timestamps and exist only in temp files.
        redaction = hashlib.sha256(
            b"searchright-redaction-regression-fixture"
        ).hexdigest()
        bundle = hashlib.sha256(b"searchright-bundle-regression-fixture").hexdigest()
        toolchain = "-".join(("nightly", "2026", "12", "17"))
        fixtures = (
            (
                "scripts/check_redaction_policy.py",
                'secret = "' + redaction + '"\n',
                redaction,
                1,
            ),
            (
                "tests/test_institutional_governance_privacy_collaboration.py",
                'secret = "' + redaction + '"\n',
                redaction,
                1,
            ),
            ("scripts/review_bundle.py", 'API_KEY = "' + bundle + '"\n', bundle, 1),
            (
                "requirements/rust-tools.json",
                json.dumps({"public_api_nightly_toolchain": toolchain}, indent=2)
                + "\n",
                toolchain,
                2,
            ),
        )
        for path, body, _, _ in fixtures:
            self.put(path, body)
        commit = self.commit()
        records = [
            {
                "commit": commit,
                "path": path,
                "rule_id": "generic-api-key",
                "line": line,
                "value_sha256": hashlib.sha256(value.encode()).hexdigest(),
                "reason": "Invented redaction, bundle or compiler-selector test fixture.",
                "evidence_urls": [
                    "https://github.com/example/project/commit/" + commit
                ],
            }
            for path, _, value, line in fixtures
        ]
        registry = self.directory / "secret-reviews.json"
        config = self.directory / "gitleaks.toml"
        config.write_text("[extend]\nuseDefault = true\n", encoding="utf-8")

        def scan_with(entries: list[dict], *, staged: bool = False) -> tuple[int, dict]:
            registry.write_text(
                json.dumps({"schema_version": 1, "findings": entries}), encoding="utf-8"
            )
            with patch.object(secrets_scan, "TRUSTED_REVIEWED_FINDINGS", registry):
                return secrets_scan.scan(
                    self.root,
                    config_path=config,
                    binary=GITLEAKS_BINARY,
                    **({"staged": True} if staged else {"full_history": True}),
                )

        def assert_counts(
            result: tuple[int, dict], reviewed: int, blocking: int
        ) -> None:
            code, summary = result
            self.assertEqual(
                (code, summary["reviewed_nonsecret_count"], summary["finding_count"]),
                (int(blocking > 0), reviewed, blocking),
            )
            for _, _, value, _ in fixtures:
                self.assertNotIn(value, json.dumps(summary))

        assert_counts(scan_with([]), 0, 4)
        assert_counts(scan_with(records), 4, 0)
        for index in range(len(records)):
            for field, replacement in (
                ("commit", "f" * 40),
                ("path", "other.txt"),
                ("rule_id", "github-pat"),
                ("line", 999),
                ("value_sha256", "0" * 64),
            ):
                with self.subTest(fixture=index, field=field):
                    changed = [dict(entry) for entry in records]
                    changed[index][field] = replacement
                    assert_counts(scan_with(changed), 3, 1)
        self.git("reset", "--soft", self.base)
        assert_counts(scan_with(records, staged=True), 0, 4)
        self.git("reset", "--hard", commit)
        neighbor = hashlib.sha256(
            b"searchright-unreviewed-neighbor-fixture"
        ).hexdigest()
        self.put("neighbor.txt", "api_key = " + neighbor + "\n")
        self.commit()
        assert_counts(scan_with(records), 4, 1)


if __name__ == "__main__":
    unittest.main()
