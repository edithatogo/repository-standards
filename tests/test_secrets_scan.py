"""Behavioral tests: secret withholding, fail-closed errors and commit coverage."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import secrets_scan as scanner


# Independent of the implementation. Every review fixture shares this hard limit.
EXPECTED_REVIEW_REGISTRY_BYTES = 320 * 1024


class RepositoryCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="test-secrets-")
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)
        self.root = self.directory / "repo"
        self.root.mkdir()
        self.config = self.directory / "trusted.toml"
        self.config.write_text("[extend]\nuseDefault = true\n", encoding="utf-8")
        self.merge_registry = self.directory / "reviewed-merge-copies.json"
        self.merge_registry.write_text('{"schema_version": 1, "copies": []}\n')
        self.enterContext(patch.object(scanner, "TRUSTED_MERGE_COPIES", self.merge_registry))
        self.git("init", "--quiet")
        self.git("config", "user.name", "Synthetic Test")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("config", "commit.gpgSign", "false")
        (self.root / "README.md").write_text(
            "Synthetic regression fixture.\n", encoding="utf-8"
        )
        self.git("add", "README.md")
        self.git("commit", "--quiet", "-m", "Initial fixture")
        self.base = self.git("rev-parse", "HEAD")

    def git(self, *args: str) -> str:
        result = subprocess.run(
            ["git", "-C", str(self.root), *args],
            capture_output=True,
            check=True,
            env={
                **os.environ,
                "GIT_CONFIG_GLOBAL": os.devnull,
                "GIT_CONFIG_NOSYSTEM": "1",
            },
        )
        return result.stdout.decode().strip()

    def fake_binary(self, report: object, code: int = 0) -> str:
        path = self.directory / "fake-gitleaks"
        path.write_text(
            "#!/usr/bin/env python3\n"
            "import json, pathlib, sys\n"
            "print('PRIVATE_SCANNER_STDOUT')\n"
            "print('PRIVATE_SCANNER_STDERR', file=sys.stderr)\n"
            "target = pathlib.Path(sys.argv[sys.argv.index('--report-path') + 1])\n"
            f"target.write_text({json.dumps(json.dumps(report))})\n"
            f"sys.exit({code})\n",
            encoding="utf-8",
        )
        path.chmod(stat.S_IRWXU)
        return str(path)

    def scan(self, **kwargs: object) -> tuple[int, dict]:
        return scanner.scan(self.root, config_path=self.config, **kwargs)


class SecretOutputTests(RepositoryCase):
    def test_public_summary_drops_all_sensitive_metadata(self) -> None:
        finding = {
            "RuleID": "github-pat",
            "File": "folder/evil\n::error::injection.txt",
            "StartLine": 7,
            "Secret": "PRIVATE_SECRET",
            "Match": "PRIVATE_CONTEXT",
            "Author": "PRIVATE_AUTHOR",
            "Email": "PRIVATE_EMAIL",
            "Message": "PRIVATE_COMMIT_MESSAGE",
            "Fingerprint": "PRIVATE_FINGERPRINT",
        }
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code, summary = self.scan(binary=self.fake_binary([finding], 1))
        rendered = json.dumps(summary, ensure_ascii=True)
        self.assertEqual(code, 1)
        self.assertEqual(stdout.getvalue(), "")
        self.assertEqual(stderr.getvalue(), "")
        self.assertNotIn("PRIVATE_", rendered)
        self.assertNotIn("\n", rendered)
        self.assertEqual(summary["findings"][0]["line"], 7)
        self.assertEqual(set(summary["findings"][0]), {"rule_id", "file", "line"})

    def test_paths_cannot_disclose_external_absolute_paths(self) -> None:
        for path in (
            "/home/private/credentials.txt",
            "../../private.txt",
            "C:\\private\\secret.txt",
        ):
            self.assertEqual(scanner.safe_path(path, self.root), "<outside-repository>")
        self.assertEqual(
            scanner.safe_path(str(self.root / "file.txt"), self.root), "file.txt"
        )

    def test_invalid_rule_and_line_metadata_are_not_forwarded(self) -> None:
        summary = scanner.summarise(
            [
                {
                    "RuleID": "secret\n::error::",
                    "StartLine": "PRIVATE_LINE",
                    "File": None,
                }
            ],
            self.root,
        )
        self.assertEqual(
            summary["findings"],
            [{"rule_id": "<invalid-rule>", "file": "<invalid-path>", "line": None}],
        )

    def test_scanner_failure_never_becomes_clean(self) -> None:
        with self.assertRaisesRegex(scanner.ScanError, "scanner_failed"):
            self.scan(binary=self.fake_binary([], 2))
        with self.assertRaisesRegex(
            scanner.ScanError, "scanner_failed_without_findings"
        ):
            self.scan(binary=self.fake_binary([], 1))

    def test_missing_scanner_is_an_error(self) -> None:
        with self.assertRaisesRegex(scanner.ScanError, "scanner_unavailable"):
            self.scan(binary=str(self.directory / "does-not-exist"))

    def test_malformed_report_is_an_error(self) -> None:
        with self.assertRaisesRegex(scanner.ScanError, "invalid_scanner_report"):
            self.scan(binary=self.fake_binary({"Secret": "PRIVATE_SECRET"}))

    def test_report_findings_override_incorrect_zero_exit(self) -> None:
        code, summary = self.scan(
            binary=self.fake_binary([{"RuleID": "rule", "File": "a", "StartLine": 1}])
        )
        self.assertEqual(code, 1)
        self.assertEqual(summary["status"], "findings")

    def test_safe_cli_error_is_json_and_does_not_echo_arguments(self) -> None:
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            code = scanner.main(["--unknown-PRIVATE_ARGUMENT"])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(stdout.getvalue())["error"], "invalid_arguments")
        self.assertNotIn("PRIVATE_ARGUMENT", stdout.getvalue())

    def test_io_failure_does_not_expose_exception_details(self) -> None:
        stdout = io.StringIO()
        with (
            patch.object(scanner, "scan", side_effect=OSError("PRIVATE_IO_DETAILS")),
            contextlib.redirect_stdout(stdout),
        ):
            code = scanner.main([])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(stdout.getvalue())["error"], "scan_io_failed")
        self.assertNotIn("PRIVATE_IO_DETAILS", stdout.getvalue())

    def test_disabled_default_rules_fail_closed(self) -> None:
        self.config.write_text(
            '[extend]\nuseDefault = true\ndisabledRules = ["github-pat"]\n'
        )
        with self.assertRaisesRegex(scanner.ScanError, "default_rules_required"):
            self.scan(binary=self.fake_binary([]))

    def test_invalid_revision_cannot_inject_git_options(self) -> None:
        with self.assertRaisesRegex(scanner.ScanError, "invalid_revision"):
            self.scan(base="--all --output=/tmp/exfil", binary=self.fake_binary([]))

    def test_private_reports_are_removed_after_scan(self) -> None:
        captured: list[Path] = []
        original = subprocess.run

        def inspect(command, *args, **kwargs):
            if "--report-path" in command:
                report = Path(command[command.index("--report-path") + 1])
                captured.append(report)
                self.assertEqual(stat.S_IMODE(report.parent.stat().st_mode), 0o700)
                self.assertEqual(stat.S_IMODE(report.stat().st_mode), 0o600)
                self.assertIn("--ignore-gitleaks-allow", command)
                ignored = Path(command[command.index("--gitleaks-ignore-path") + 1])
                self.assertEqual(ignored.read_bytes(), b"")
            return original(command, *args, **kwargs)

        with patch.object(scanner.subprocess, "run", side_effect=inspect):
            self.scan(binary=self.fake_binary([]))
        self.assertEqual(len(captured), 1)
        self.assertFalse(captured[0].exists())


class ReviewedFindingTests(RepositoryCase):
    def setUp(self) -> None:
        super().setUp()
        self.value = "PUBLIC-OBJECT"
        self.finding = {
            "RuleID": "generic-api-key",
            "File": "inventory.json",
            "StartLine": 3,
            "Commit": self.base,
            "Secret": self.value,
            "Match": "PRIVATE_CONTEXT",
        }
        self.admission = {
            "commit": self.base,
            "path": "inventory.json",
            "rule_id": "generic-api-key",
            "line": 3,
            "value_sha256": hashlib.sha256(self.value.encode()).hexdigest(),
            "reason": "Reviewed public-object regression fixture, only in a temporary test repository.",
            "evidence_urls": ["https://github.com/example/project/commit/" + self.base],
        }
        self.registry = self.directory / "reviewed-findings.json"
        self.write_registry()
        patcher = patch.object(
            scanner, "TRUSTED_REVIEWED_FINDINGS", self.registry, create=True
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def write_registry(self, entries: list | None = None) -> None:
        self.registry.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "findings": [self.admission] if entries is None else entries,
                }
            ),
            encoding="utf-8",
        )

    def test_exact_reviewed_finding_is_explicit_and_value_free(self) -> None:
        code, summary = self.scan(binary=self.fake_binary([self.finding], 1))
        self.assertEqual(code, 0)
        self.assertEqual(summary["status"], "reviewed_nonsecret")
        self.assertEqual(summary["finding_count"], 0)
        self.assertEqual(summary["detected_finding_count"], 1)
        self.assertEqual(summary["reviewed_nonsecret_count"], 1)
        self.assertEqual(summary["findings"], [])
        self.assertNotIn(self.value, json.dumps(summary))
        self.assertNotIn("PRIVATE_CONTEXT", json.dumps(summary))

    def test_every_identity_mismatch_still_blocks(self) -> None:
        for field, replacement in (
            ("Commit", "1" * 40),
            ("File", "other.json"),
            ("File", "./inventory.json"),
            ("File", "nested/../inventory.json"),
            ("File", str(self.root / "inventory.json")),
            ("RuleID", "github-pat"),
            ("StartLine", 4),
            ("StartLine", True),
            ("Secret", "DIFFERENT"),
            ("Secret", ""),
            ("Secret", None),
            ("Secret", 123),
            ("Commit", None),
            ("Commit", ""),
            ("Commit", 123),
        ):
            with self.subTest(field=field, replacement=replacement):
                finding = {**self.finding, field: replacement}
                code, summary = self.scan(binary=self.fake_binary([finding], 1))
                self.assertEqual((code, summary["finding_count"]), (1, 1))
                self.assertEqual(summary["reviewed_nonsecret_count"], 0)
        for field in ("Secret", "Commit"):
            with self.subTest(missing=field):
                finding = {
                    key: value for key, value in self.finding.items() if key != field
                }
                code, summary = self.scan(binary=self.fake_binary([finding], 1))
                self.assertEqual((code, summary["reviewed_nonsecret_count"]), (1, 0))

    def test_staged_findings_never_use_a_commit_admission(self) -> None:
        code, summary = self.scan(
            staged=True, binary=self.fake_binary([self.finding], 1)
        )
        self.assertEqual((code, summary["reviewed_nonsecret_count"]), (1, 0))

    def test_mixed_reviewed_and_unmatched_findings_still_block(self) -> None:
        other = {**self.finding, "Secret": "UNREVIEWED"}
        code, summary = self.scan(binary=self.fake_binary([self.finding, other], 1))
        self.assertEqual((code, summary["status"]), (1, "findings"))
        self.assertEqual(summary["finding_count"], 1)
        self.assertEqual(summary["reviewed_nonsecret_count"], 1)
        self.assertEqual(summary["detected_finding_count"], 2)
        self.assertNotIn("UNREVIEWED", json.dumps(summary))

    def test_distinct_values_at_one_coordinate_are_reviewed_individually(self) -> None:
        second_value = "SECOND-PUBLIC-OBJECT"
        second_entry = {
            **self.admission,
            "value_sha256": hashlib.sha256(second_value.encode()).hexdigest(),
        }
        self.write_registry([self.admission, second_entry])
        second_finding = {**self.finding, "Secret": second_value}
        extra_finding = {**self.finding, "Secret": "UNREVIEWED-THIRD-VALUE"}
        code, summary = self.scan(
            binary=self.fake_binary([self.finding, second_finding, extra_finding], 1)
        )
        self.assertEqual(code, 1)
        self.assertEqual(summary["reviewed_nonsecret_count"], 2)
        self.assertEqual(summary["finding_count"], 1)
        self.assertNotIn(second_value, json.dumps(summary))
        self.assertNotIn("UNREVIEWED-THIRD-VALUE", json.dumps(summary))

        code, summary = self.scan(binary=self.fake_binary([self.finding, second_finding], 1))
        self.assertEqual((code, summary["status"]), (0, "reviewed_nonsecret"))
        self.assertEqual(summary["reviewed_nonsecret_count"], 2)

    def test_scanner_failure_is_not_admitted(self) -> None:
        with self.assertRaisesRegex(scanner.ScanError, "scanner_failed"):
            self.scan(binary=self.fake_binary([self.finding], 2))

    def test_target_registry_and_environment_cannot_supply_admissions(self) -> None:
        target = self.root / "privacy" / "reviewed-findings.json"
        target.parent.mkdir()
        target.write_bytes(self.registry.read_bytes())
        self.write_registry([])
        with patch.dict(os.environ, {"PRIVACY_REVIEWED_FINDINGS": str(target)}):
            code, summary = self.scan(binary=self.fake_binary([self.finding], 1))
        self.assertEqual((code, summary["reviewed_nonsecret_count"]), (1, 0))

    def test_registry_is_revalidated_for_every_scan(self) -> None:
        self.scan(binary=self.fake_binary([self.finding], 1))
        self.registry.write_text("not JSON", encoding="utf-8")
        with self.assertRaisesRegex(scanner.ScanError, "invalid_reviewed_findings"):
            self.scan(binary=self.fake_binary([]))

    def test_oversized_registry_fails_closed(self) -> None:
        self.registry.write_bytes(b" " * (scanner.MAX_REVIEW_REGISTRY_BYTES + 1))
        with self.assertRaisesRegex(scanner.ScanError, "invalid_reviewed_findings"):
            self.scan(binary=self.fake_binary([]))

    def test_malformed_or_ambiguous_registry_fails_closed(self) -> None:
        cases = [
            {},
            [],
            {"schema_version": True, "findings": []},
            {"schema_version": 2, "findings": []},
            {"schema_version": 1, "findings": [], "extra": True},
            {"schema_version": 1, "findings": {}},
            {"schema_version": 1, "findings": [self.admission, self.admission]},
        ]
        for field, value in (
            ("commit", "HEAD"),
            ("commit", "0" * 40),
            ("path", "../inventory.json"),
            ("path", "./inventory.json"),
            ("path", "/inventory.json"),
            ("path", "folder\\inventory.json"),
            ("path", "inventory\n.json"),
            ("rule_id", "*"),
            ("line", True),
            ("line", 0),
            ("value_sha256", "*"),
            ("reason", ""),
            ("evidence_urls", []),
        ):
            cases.append(
                {"schema_version": 1, "findings": [{**self.admission, field: value}]}
            )
        for value in cases:
            with self.subTest(registry=value):
                self.registry.write_text(json.dumps(value), encoding="utf-8")
                with self.assertRaisesRegex(
                    scanner.ScanError, "invalid_reviewed_findings"
                ):
                    self.scan(binary=self.fake_binary([]))
        # Reject duplicate object keys at both top level and finding level.
        for value in (
            '{"schema_version":1,"schema_version":1,"findings":[]}',
            '{"schema_version":1,"findings":['
            + json.dumps(self.admission).replace(
                '{"commit":', '{"commit":"1","commit":', 1
            )
            + "]}",
        ):
            self.registry.write_text(value, encoding="utf-8")
            with self.assertRaisesRegex(scanner.ScanError, "invalid_reviewed_findings"):
                self.scan(binary=self.fake_binary([]))

    def test_registry_failure_cli_is_redacted_exit_two(self) -> None:
        self.registry.write_text("PRIVATE_REGISTRY_DATA", encoding="utf-8")
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            code = scanner.main(
                ["--root", str(self.root), "--binary", self.fake_binary([])]
            )
        self.assertEqual(code, 2)
        self.assertEqual(
            json.loads(stdout.getvalue())["error"], "invalid_reviewed_findings"
        )
        self.assertNotIn("PRIVATE_REGISTRY_DATA", stdout.getvalue())

    def test_non_posix_report_does_not_apply_admissions(self) -> None:
        with patch.object(scanner, "PRIVATE_MATCH_PROCESSING", False, create=True):
            code, summary = self.scan(binary=self.fake_binary([self.finding], 1))
        self.assertEqual((code, summary["reviewed_nonsecret_count"]), (1, 0))

    def test_private_report_permissions_are_verified_after_scanner_write(self) -> None:
        original = subprocess.run
        reports: list[Path] = []

        def inspect(command, *args, **kwargs):
            result = original(command, *args, **kwargs)
            if "--report-path" in command:
                report = Path(command[command.index("--report-path") + 1])
                reports.append(report)
                self.assertEqual(kwargs["umask"], 0o077)
                self.assertIn("--redact=0", command)
                self.assertEqual(stat.S_IMODE(report.stat().st_mode), 0o600)
                self.assertEqual(stat.S_IMODE(report.parent.stat().st_mode), 0o700)
                self.assertIn(self.value, report.read_text())
            return result

        with patch.object(scanner.subprocess, "run", side_effect=inspect):
            self.scan(binary=self.fake_binary([self.finding], 1))
        self.assertEqual(len(reports), 1)
        self.assertFalse(reports[0].exists())

    def test_report_permissions_cannot_be_broadened(self) -> None:
        original = subprocess.run

        def broaden(command, *args, **kwargs):
            result = original(command, *args, **kwargs)
            if "--report-path" in command:
                Path(command[command.index("--report-path") + 1]).chmod(0o644)
            return result

        with (
            patch.object(scanner.subprocess, "run", side_effect=broaden),
            self.assertRaisesRegex(scanner.ScanError, "unsafe_private_report"),
        ):
            self.scan(binary=self.fake_binary([self.finding], 1))

    def test_error_paths_remove_raw_reports_and_keep_public_errors_safe(self) -> None:
        for failure in (
            "scanner",
            "timeout",
            "malformed",
            "permissions",
            "hardlink",
            "symlink",
        ):
            with self.subTest(failure=failure):
                original = subprocess.run
                captured: list[Path] = []

                def fail(
                    command,
                    *args,
                    _original=original,
                    _captured=captured,
                    _failure=failure,
                    **kwargs,
                ):
                    result = _original(command, *args, **kwargs)
                    if "--report-path" in command:
                        report = Path(command[command.index("--report-path") + 1])
                        _captured.append(report)
                        if _failure == "timeout":
                            raise subprocess.TimeoutExpired(
                                command,
                                1,
                                output="PRIVATE_STDOUT",
                                stderr="PRIVATE_STDERR",
                            )
                        if _failure == "malformed":
                            report.write_text("PRIVATE_MALFORMED_JSON")
                        if _failure == "permissions":
                            report.chmod(0o644)
                        if _failure == "hardlink":
                            os.link(report, report.parent / "linked-report")
                        if _failure == "symlink":
                            moved = report.with_name("moved-report")
                            report.rename(moved)
                            report.symlink_to(moved)
                    return result

                output, errors = io.StringIO(), io.StringIO()
                with (
                    patch.object(scanner.subprocess, "run", side_effect=fail),
                    contextlib.redirect_stdout(output),
                    contextlib.redirect_stderr(errors),
                ):
                    code = scanner.main(
                        [
                            "--root",
                            str(self.root),
                            "--binary",
                            self.fake_binary(
                                [self.finding], 2 if failure == "scanner" else 1
                            ),
                        ]
                    )
                self.assertEqual(code, 2)
                self.assertEqual(json.loads(output.getvalue())["status"], "error")
                self.assertNotIn("PRIVATE_", output.getvalue() + errors.getvalue())
                self.assertNotIn(self.value, output.getvalue() + errors.getvalue())
                self.assertEqual(len(captured), 1)
                self.assertFalse(captured[0].exists())
                self.assertFalse(captured[0].parent.exists())


GITLEAKS_BINARY = os.environ.get("GITLEAKS_BINARY") or shutil.which("gitleaks")


class PublishedReceiptReviewTests(unittest.TestCase):
    def test_pelican_harness_digests_bind_only_the_verified_history(self) -> None:
        commit = "f646322ffa5336028079e8836720f1e0cc5caaf0"
        path = (
            "benchmark/evidence/all-tracks-2026-12-15/validation/"
            "attempt2-full-harness-receipt.json"
        )
        expected = {
            (commit, path, "generic-api-key", 37,
             "5d5269d9880519f90fd3145941a07f0dc372b965d3649f38456c0bdbc7ba9b0d"),
            (commit, path, "generic-api-key", 390,
             "ea359064907e217b69ee46bafd8ccb145fc221c74628e9f88e7d73a4919a65b0"),
        }
        reviewed = scanner.load_reviewed_findings()
        self.assertEqual({item for item in reviewed if item[0] == commit}, expected)
        for identity in expected:
            for index, replacement in enumerate(
                ("0" * 40, "another-receipt.json", "github-pat", 1, "0" * 64)
            ):
                altered = list(identity)
                altered[index] = replacement
                self.assertNotIn(tuple(altered), reviewed)

    def test_clinical_provenance_reviews_bind_exact_history_occurrences(self) -> None:
        commit = "4a164af28f78562d081cef26fc44ff702ce2a2a9"
        prefix = "research/analyses/irukandji-clinical-information-2026-12-13/"
        revision_digest = (
            "80216116d8e463a595744d32155e7353e88305af03281a2bbce4f2f42c8ef26a"
        )
        artifact_digest = (
            "2526bf82bdce4079d3c09fe7704c127c76e38534cfd6977456ccb2babbdf3156"
        )
        expected = {
            (commit, prefix + "api-staging-repair.json", "generic-api-key", 3, revision_digest),
            (commit, prefix + "release-review.json", "generic-api-key", 27, artifact_digest),
            (commit, prefix + "release-review.json", "generic-api-key", 157, revision_digest),
        }
        actual = {
            item for item in scanner.load_reviewed_findings() if item[0] == commit
        }
        self.assertEqual(actual, expected)

    def test_atlas_review_binds_every_approved_location_and_value(self) -> None:
        source = "https://github.com/edithatogo/global-medicines-atlas/blob/"
        records = json.loads(scanner.TRUSTED_REVIEWED_FINDINGS.read_bytes())
        approved = set()
        for entry in records["findings"]:
            url = entry["evidence_urls"][0]
            if not url.startswith(source):
                continue
            self.assertEqual(
                url,
                f"{source}{entry['commit']}/{entry['path']}#L{entry['line']}",
            )
            approved.add(
                (
                    entry["commit"], entry["path"], entry["rule_id"],
                    entry["line"], entry["value_sha256"],
                )
            )
        self.assertEqual(len(approved), 122)
        encoded = json.dumps(sorted(approved), separators=(",", ":")).encode()
        self.assertEqual(
            hashlib.sha256(encoded).hexdigest(),
            "c7b884063458cdec99e71fa9002ea5f71af41d4e90277c662cef19d8f8eba044",
        )
        current = scanner.load_reviewed_findings()
        self.assertTrue(approved <= current)
        for commit, path, rule, line, digest in approved:
            self.assertNotIn((commit, path, rule, line, "0" * 64), current)
            self.assertNotIn(("0" * 40, path, rule, line, digest), current)

    def test_exact_receipt_label_identities_are_registered(self) -> None:
        commit = "46f250de85e37b5834226ada1bef36b2eca0f317"
        digests = (
            "f81bdcf14cd6ac64d37fa7060cac7eb2deb3712eefc47cc93d9af5c85c586521",
            "a93b6b2bcc6df3907a13427dc73d776df1cfad0a73c6b55068b01e55e3349975",
            "9b59d997d109bc570b3594cdb944523232bc68e6b38b693bfe197b0c6a8e2263",
            "cf4f1e86a58bb447aa733a701d2ac394254b76e7b776deb4f799080c9ff7c759",
        )
        paths = {
            "research/qualification/baseb2-independent-structural-checks.json": (
                165,
                200,
                207,
                225,
            ),
            "research/qualification/pr198-active-plan-graph-independent-review-v2-2026-12-10.json": (
                308,
                343,
                350,
                368,
            ),
        }
        expected = {
            (commit, path, "generic-api-key", line, digest)
            for path, lines in paths.items()
            for line, digest in zip(lines, digests, strict=True)
        }
        actual = {
            item for item in scanner.load_reviewed_findings() if item[0] == commit
        }
        self.assertEqual(actual, expected)


@unittest.skipUnless(
    GITLEAKS_BINARY, "Verified Gitleaks binary not available; set GITLEAKS_BINARY"
)
class GitleaksIntegrationTests(RepositoryCase):
    @staticmethod
    def synthetic_secret() -> str:
        # Construct a synthetic pattern only in temporary fixtures, never a credential.
        return "ghp_" + hashlib.sha256(b"synthetic-regression-canary").hexdigest()[:36]

    def test_provenance_hash_projection_preserves_exact_history_controls(self) -> None:
        # Fixed invented bytes keep detector entropy independent of commit timestamps.
        revision = hashlib.sha256(b"synthetic-regression-provenance-revision").hexdigest()[:40]
        repair = json.dumps({"initial_api_head": revision}, indent=2) + "\n"
        digest = hashlib.sha256(repair.encode()).hexdigest()
        review = json.dumps(
            {
                "bindings_sha256": {"api_staging_repair": digest},
                "normalization_delta": {"initial_API_head_not_accepted": revision},
            },
            indent=2,
        ) + "\n"
        (self.root / "repair.json").write_text(repair)
        (self.root / "review.json").write_text(review)
        self.git("add", ".")
        self.git("commit", "--quiet", "-m", "Invented provenance receipts")
        commit = self.git("rev-parse", "HEAD")
        entries = [
            {
                "commit": commit,
                "path": name,
                "rule_id": "generic-api-key",
                "line": next(
                    i for i, line in enumerate(body.splitlines(), 1)
                    if json.dumps(value) in line
                ),
                "value_sha256": hashlib.sha256(value.encode()).hexdigest(),
                "reason": "Invented public-provenance fixture in a temporary repository.",
                "evidence_urls": ["https://github.com/example/project/commit/" + commit],
            }
            for name, body, value in (
                ("repair.json", repair, revision),
                ("review.json", review, digest),
                ("review.json", review, revision),
            )
        ]
        registry = self.directory / "provenance-reviews.json"

        def scan_with(records, *, staged=False):
            registry.write_text(json.dumps({"schema_version": 1, "findings": records}))
            with patch.object(scanner, "TRUSTED_REVIEWED_FINDINGS", registry):
                return self.scan(
                    binary=GITLEAKS_BINARY,
                    **({"staged": True} if staged else {"full_history": True}),
                )

        code, summary = scan_with([])
        self.assertEqual((code, summary["finding_count"]), (1, 3))
        code, summary = scan_with(entries)
        self.assertEqual(
            (code, summary["reviewed_nonsecret_count"], summary["finding_count"]),
            (0, 3, 0),
        )
        for field, replacement in (
            ("commit", "f" * 40),
            ("path", "other.json"),
            ("rule_id", "github-pat"),
            ("line", 999),
            ("value_sha256", "0" * 64),
        ):
            with self.subTest(mismatched_field=field):
                changed = [dict(entry) for entry in entries]
                changed[0][field] = replacement
                code, summary = scan_with(changed)
                self.assertEqual(
                    (code, summary["reviewed_nonsecret_count"], summary["finding_count"]),
                    (1, 2, 1),
                )
        self.git("reset", "--soft", self.base)
        code, summary = scan_with(entries, staged=True)
        self.assertEqual(
            (code, summary["reviewed_nonsecret_count"], summary["finding_count"]),
            (1, 0, 3),
        )
        self.git("reset", "--hard", commit)
        projected = json.dumps({"initial_source_commit": revision}, indent=2) + "\n"
        (self.root / "repair.json").write_text(projected)
        (self.root / "review.json").write_text(
            json.dumps(
                {
                    "bindings_sha256": {
                        "staging_repair_receipt": hashlib.sha256(projected.encode()).hexdigest()
                    },
                    "normalization_delta": {"rejected_source_commit": revision},
                },
                indent=2,
            ) + "\n"
        )
        self.git("add", ".")
        code, summary = scan_with(entries, staged=True)
        self.assertEqual((code, summary["detected_finding_count"]), (0, 0))
        self.git("commit", "--quiet", "-m", "Explicit provenance field labels")
        code, summary = scan_with(entries)
        self.assertEqual(
            (code, summary["reviewed_nonsecret_count"], summary["finding_count"]),
            (0, 3, 0),
        )
        (self.root / "neighbor.txt").write_text(
            "api_key = " + hashlib.sha256(b"unreviewed-provenance-neighbor").hexdigest() + "\n"
        )
        self.git("add", ".")
        self.git("commit", "--quiet", "-m", "Additional unreviewed fixture")
        code, summary = scan_with(entries)
        self.assertEqual(
            (code, summary["reviewed_nonsecret_count"], summary["finding_count"]),
            (1, 3, 1),
        )
        self.assertNotIn(revision, json.dumps(summary))
        self.assertNotIn(digest, json.dumps(summary))

    def test_receipt_labels_keep_exact_mismatch_staged_and_neighbor_gates(self) -> None:
        # Invented categorical labels; no production matched value enters a fixture.
        labels = [
            f"PR{900}_receiving",
            f"T{99}_completion",
            f"canonical_PR{901}",
            f"PR{902}_main_receiving",
        ]
        document = {
            "evidence": [
                {"key": label, "path": f"receipt-{i}.json", "bytes": 7}
                for i, label in enumerate(labels)
            ]
        }
        body = json.dumps(document, indent=2) + "\n"
        names = ("review.json", "structural-checks.json")
        for name in names:
            (self.root / name).write_text(body)
        self.git("add", ".")
        self.git("commit", "--quiet", "-m", "Invented evidence labels")
        commit = self.git("rev-parse", "HEAD")
        entries = [
            {
                "commit": commit,
                "path": name,
                "rule_id": "generic-api-key",
                "line": next(
                    i
                    for i, line in enumerate(body.splitlines(), 1)
                    if json.dumps(label) in line
                ),
                "value_sha256": hashlib.sha256(label.encode()).hexdigest(),
                "reason": "Invented receipt-label fixture used only in a temporary test repository.",
                "evidence_urls": [
                    "https://github.com/example/project/commit/" + commit
                ],
            }
            for name in names
            for label in labels
        ]
        registry = self.directory / "receipt-reviews.json"

        def scan_with(entries, *, staged=False):
            registry.write_text(json.dumps({"schema_version": 1, "findings": entries}))
            with patch.object(scanner, "TRUSTED_REVIEWED_FINDINGS", registry):
                return self.scan(
                    binary=GITLEAKS_BINARY,
                    **({"staged": True} if staged else {"full_history": True}),
                )

        code, summary = scan_with([])
        self.assertEqual(
            (code, summary["detected_finding_count"], summary["finding_count"]),
            (1, 8, 8),
        )
        code, summary = scan_with(entries)
        self.assertEqual(
            (code, summary["reviewed_nonsecret_count"], summary["finding_count"]),
            (0, 8, 0),
        )
        for field, replacement in (
            ("commit", "f" * 40),
            ("path", "other.json"),
            ("rule_id", "github-pat"),
            ("line", 999),
            ("value_sha256", "0" * 64),
        ):
            with self.subTest(mismatched_field=field):
                changed = [dict(entry) for entry in entries]
                changed[0][field] = replacement
                code, summary = scan_with(changed)
                self.assertEqual(
                    (
                        code,
                        summary["reviewed_nonsecret_count"],
                        summary["finding_count"],
                    ),
                    (1, 7, 1),
                )
        self.git("reset", "--soft", self.base)
        code, summary = scan_with(entries, staged=True)
        self.assertEqual(
            (code, summary["reviewed_nonsecret_count"], summary["finding_count"]),
            (1, 0, 8),
        )
        self.git("reset", "--hard", commit)
        (self.root / "neighbor.txt").write_text(
            "api_key = "
            + hashlib.sha256(b"unreviewed-neighbor-fixture").hexdigest()
            + "\n"
        )
        self.git("add", "neighbor.txt")
        self.git("commit", "--quiet", "-m", "Unreviewed neighboring fixture")
        code, summary = scan_with(entries)
        self.assertEqual(
            (
                code,
                summary["detected_finding_count"],
                summary["reviewed_nonsecret_count"],
                summary["finding_count"],
            ),
            (1, 9, 8, 1),
        )
        for label in labels:
            self.assertNotIn(label, json.dumps(summary))

    def test_offline_mount_scans_history_across_owner_boundary(self) -> None:
        root = self.root.resolve()
        with (
            patch.object(scanner, "OFFLINE_CONSUMER_MOUNT", root),
            patch.dict(os.environ, {"GIT_TEST_ASSUME_DIFFERENT_OWNER": "true"}),
        ):
            with self.assertRaisesRegex(scanner.ScanError, "git_validation_failed"):
                scanner.scan(root, full_history=True, binary=GITLEAKS_BINARY)
            code, summary = scanner.scan(
                root,
                full_history=True,
                binary=GITLEAKS_BINARY,
                offline_container=True,
            )
        self.assertEqual(code, 0)
        self.assertEqual(summary["status"], "clean")

    def test_real_cli_exact_admission_and_extra_secret_resistance(self) -> None:
        self.verify_exact_admission(
            hashlib.sha256(b"public-object-regression-fixture").hexdigest()[:40]
        )

    def test_real_cli_exact_sha256_admission_and_extra_secret_resistance(self) -> None:
        self.verify_exact_admission(
            hashlib.sha256(b"public-object-regression-fixture").hexdigest()
        )

    def test_merge_only_and_removed_side_branch_secrets_are_both_scanned(self) -> None:
        original_branch = self.git("branch", "--show-current")
        side_value = "ghp_" + hashlib.sha256(b"fictional-side-canary").hexdigest()[:36]
        merge_value = "ghp_" + hashlib.sha256(b"fictional-merge-canary").hexdigest()[:36]
        self.git("checkout", "--quiet", "-b", "side")
        (self.root / "side.txt").write_text(side_value + "\n")
        self.git("add", "side.txt")
        self.git("commit", "--quiet", "-m", "Synthetic side commit")
        self.git("checkout", "--quiet", original_branch)
        (self.root / "main.txt").write_text("main branch\n")
        self.git("add", "main.txt")
        self.git("commit", "--quiet", "-m", "Synthetic main commit")
        self.git("merge", "--quiet", "--no-ff", "--no-commit", "side")
        self.git("rm", "--force", "--quiet", "side.txt")
        (self.root / "merge-only.txt").write_text(merge_value + "\n")
        self.git("add", "merge-only.txt")
        self.git("commit", "--quiet", "-m", "Synthetic merge resolution")

        for options in ({"full_history": True}, {"base": self.base}):
            with self.subTest(options=options):
                code, summary = self.scan(binary=GITLEAKS_BINARY, **options)
                self.assertEqual(code, 1)
                paths = {finding["file"] for finding in summary["findings"]}
                self.assertIn("side.txt", paths)
                self.assertIn("merge-only.txt", paths)
                self.assertNotIn(side_value, json.dumps(summary))
                self.assertNotIn(merge_value, json.dumps(summary))

    def test_real_cli_distinct_values_on_one_line_remain_individually_blocking(
        self,
    ) -> None:
        values = [
            hashlib.sha256(label).hexdigest()
            for label in (b"public-first", b"public-second", b"unreviewed-third")
        ]
        source = self.root / "checksums.json"
        source.write_text(
            json.dumps(
                {
                    "allocator-api2-0.2.21.tar.gz": values[0],
                    "winapi-0.3.9.tar.gz": values[1],
                    "api_key": values[2],
                }
            )
            + "\n"
        )
        self.git("add", "checksums.json")
        self.git("commit", "--quiet", "-m", "Synthetic same-line findings")
        commit = self.git("rev-parse", "HEAD")
        entries = [
            {
                "commit": commit,
                "path": "checksums.json",
                "rule_id": "generic-api-key",
                "line": 1,
                "value_sha256": hashlib.sha256(value.encode()).hexdigest(),
                "reason": "Reviewed synthetic public digest in a temporary regression fixture.",
                "evidence_urls": ["https://github.com/example/project/commit/" + commit],
            }
            for value in values[:2]
        ]
        registry = self.directory / "reviewed.json"
        registry.write_text(json.dumps({"schema_version": 1, "findings": entries}))
        with patch.object(scanner, "TRUSTED_REVIEWED_FINDINGS", registry):
            code, summary = self.scan(base=self.base, binary=GITLEAKS_BINARY)
        self.assertEqual(code, 1)
        self.assertEqual(summary["reviewed_nonsecret_count"], 2)
        self.assertEqual(summary["finding_count"], 1)
        for value in values:
            self.assertNotIn(value, json.dumps(summary))

    def test_research_provenance_merge_occurrences_require_exact_review(self) -> None:
        fields = {
            "tokenizer_revision": hashlib.sha256(
                b"synthetic-tokenizer-revision"
            ).hexdigest()[:40],
            "tokenized_train_sha256": hashlib.sha256(
                b"synthetic-token-rows"
            ).hexdigest(),
            "pretrained_tokenizer_revision": hashlib.sha256(
                b"synthetic-pretrained-tokenizer-revision"
            ).hexdigest()[:40],
            "tests/numerics/test_token_count_mixin.py": hashlib.sha256(
                b"synthetic-public-regression-source"
            ).hexdigest(),
        }
        original_branch = self.git("branch", "--show-current")
        self.git("checkout", "--quiet", "-b", "provenance")
        source = self.root / "fork-harness" / "experiments.json"
        source.parent.mkdir()
        source.write_text(json.dumps(fields | {"api_key": ""}, indent=2) + "\n")
        self.git("add", "fork-harness/experiments.json")
        self.git("commit", "--quiet", "-m", "Synthetic research provenance fixture")
        commit = self.git("rev-parse", "HEAD")
        code, summary = self.scan(full_history=True, binary=GITLEAKS_BINARY)
        self.assertEqual((code, summary["finding_count"]), (1, 4))

        entries = [
            {
                "commit": commit,
                "path": "fork-harness/experiments.json",
                "rule_id": "generic-api-key",
                "line": line,
                "value_sha256": hashlib.sha256(value.encode()).hexdigest(),
                "reason": "Reviewed synthetic provenance identifier in a temporary fixture.",
                "evidence_urls": [
                    "https://github.com/example/project/commit/" + commit
                ],
            }
            for line, value in enumerate(fields.values(), start=2)
        ]
        registry = self.directory / "reviewed.json"

        def scan_with_reviews(reviews):
            registry.write_text(json.dumps({"schema_version": 1, "findings": reviews}))
            with patch.object(scanner, "TRUSTED_REVIEWED_FINDINGS", registry):
                return self.scan(full_history=True, binary=GITLEAKS_BINARY)

        code, summary = scan_with_reviews(entries)
        self.assertEqual((code, summary["status"]), (0, "reviewed_nonsecret"))
        self.assertEqual(summary["reviewed_nonsecret_count"], 4)

        self.git("checkout", "--quiet", original_branch)
        (self.root / "main.txt").write_text("Main branch changes.\n")
        self.git("add", "main.txt")
        self.git("commit", "--quiet", "-m", "Synthetic receiving branch")
        self.git("merge", "--quiet", "--no-ff", "--no-commit", "provenance")
        source.write_text("\n" * 10 + source.read_text())
        self.git("add", "fork-harness/experiments.json")
        self.git("commit", "--quiet", "-m", "Synthetic provenance merge")
        merge_commit = self.git("rev-parse", "HEAD")
        code, summary = scan_with_reviews(entries)
        self.assertEqual(code, 1)
        self.assertEqual(summary["detected_finding_count"], 8)
        self.assertEqual(summary["reviewed_nonsecret_count"], 4)
        self.assertEqual(summary["finding_count"], 4)
        entries += [
            dict(
                entry,
                commit=merge_commit,
                line=entry["line"] + 10,
                evidence_urls=[
                    "https://github.com/example/project/commit/" + merge_commit
                ],
            )
            for entry in entries
        ]
        code, summary = scan_with_reviews(entries)
        self.assertEqual((code, summary["status"]), (0, "reviewed_nonsecret"))
        self.assertEqual(summary["detected_finding_count"], 8)
        self.assertEqual(summary["reviewed_nonsecret_count"], 8)
        self.assertEqual(summary["finding_count"], 0)
        for field, replacement in (
            ("commit", "f" * 40),
            ("path", "other/experiments.json"),
            ("rule_id", "github-pat"),
            ("line", 999),
            ("value_sha256", "0" * 64),
        ):
            with self.subTest(mismatched_field=field):
                changed = [dict(entry) for entry in entries]
                changed[2][field] = replacement
                code, summary = scan_with_reviews(changed)
                self.assertEqual(code, 1)
                self.assertEqual(summary["reviewed_nonsecret_count"], 7)
                self.assertEqual(summary["finding_count"], 1)

        fields["api_key"] = hashlib.sha256(b"unreviewed-research-neighbor").hexdigest()
        source.write_text("\n" * 10 + json.dumps(fields, indent=2) + "\n")
        self.git("add", "fork-harness/experiments.json")
        self.git("commit", "--quiet", "-m", "Unreviewed neighboring credential fixture")
        code, summary = scan_with_reviews(entries)
        self.assertEqual(code, 1)
        self.assertEqual(summary["detected_finding_count"], 9)
        self.assertEqual(summary["reviewed_nonsecret_count"], 8)
        self.assertEqual(summary["finding_count"], 1)
        for value in fields.values():
            self.assertNotIn(value, json.dumps(summary))

    def verify_exact_admission(self, value: str) -> None:
        source = self.root / "inventory.json"
        source.write_text(
            json.dumps({"privacy-" + "secrets.yml": value}, indent=2) + "\n"
        )
        self.git("add", "inventory.json")
        self.git("commit", "--quiet", "-m", "Public object fixture")
        commit = self.git("rev-parse", "HEAD")
        entry = {
            "commit": commit,
            "path": "inventory.json",
            "rule_id": "generic-api-key",
            "line": 2,
            "value_sha256": hashlib.sha256(value.encode()).hexdigest(),
            "reason": "Reviewed synthetic public object for a temporary behavioral test.",
            "evidence_urls": ["https://github.com/example/project/commit/" + commit],
        }
        tooling = self.directory / "pinned-tooling"
        (tooling / "scripts").mkdir(parents=True)
        (tooling / "privacy").mkdir()
        shutil.copyfile(scanner.__file__, tooling / "scripts" / "secrets_scan.py")
        shutil.copyfile(self.config, tooling / "privacy" / "gitleaks.toml")
        shutil.copyfile(scanner.TRUSTED_MERGE_COPIES,
                        tooling / "privacy" / "reviewed-merge-copies.json")
        registry = tooling / "privacy" / "reviewed-findings.json"
        registry.write_text(json.dumps({"schema_version": 1, "findings": [entry]}))
        command = [
            sys.executable,
            "-I",
            str(tooling / "scripts" / "secrets_scan.py"),
            "--root",
            str(self.root),
            "--binary",
            str(GITLEAKS_BINARY),
            "--base",
            self.base,
        ]
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        summary = json.loads(result.stdout)
        self.assertEqual(
            (result.returncode, summary["status"]), (0, "reviewed_nonsecret")
        )
        self.assertEqual(summary["reviewed_nonsecret_count"], 1)
        self.assertNotIn(value, result.stdout + result.stderr)

        # A repository cannot replace the trusted registry, nor hide another finding.
        target_registry = self.root / "privacy" / "reviewed-findings.json"
        target_registry.parent.mkdir()
        target_registry.write_bytes(registry.read_bytes())
        registry.write_text(json.dumps({"schema_version": 1, "findings": []}))
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        self.assertEqual(
            (result.returncode, json.loads(result.stdout)["reviewed_nonsecret_count"]),
            (1, 0),
        )
        registry.write_bytes(target_registry.read_bytes())

        (self.root / "extra.txt").write_text(
            self.synthetic_secret() + " # gitleaks:allow\n"
        )
        self.git("add", "extra.txt")
        self.git("commit", "--quiet", "-m", "Unreviewed synthetic credential fixture")
        (self.root / ".gitleaksignore").write_text(
            self.git("rev-parse", "HEAD") + ":extra.txt:github-pat:1\n"
        )
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        summary = json.loads(result.stdout)
        self.assertEqual((result.returncode, summary["status"]), (1, "findings"))
        self.assertEqual(summary["reviewed_nonsecret_count"], 1)
        self.assertGreater(summary["finding_count"], 0)
        self.assertEqual(
            summary["detected_finding_count"],
            summary["reviewed_nonsecret_count"] + summary["finding_count"],
        )
        self.assertNotIn(value, result.stdout + result.stderr)
        self.assertNotIn(self.synthetic_secret(), result.stdout + result.stderr)

    def test_algorithm_qualified_hash_preserves_nearby_credential_detection(
        self,
    ) -> None:
        value = hashlib.sha256(b"public-workflow-format-fixture").hexdigest()
        source = self.root / "capsule.json"
        fields = {"privacy-" + "secrets.yml": "sha256:" + value}
        source.write_text(json.dumps(fields, indent=2) + "\n")
        self.git("add", "capsule.json")
        self.git("commit", "--quiet", "-m", "Qualified public digest fixture")
        code, summary = self.scan(base=self.base, binary=GITLEAKS_BINARY)
        self.assertEqual((code, summary["finding_count"]), (0, 0))

        credential = hashlib.sha256(b"synthetic-nearby-credential-canary").hexdigest()
        fields["api_" + "key"] = credential
        source.write_text(json.dumps(fields, indent=2) + "\n")
        self.git("add", "capsule.json")
        self.git("commit", "--quiet", "-m", "Nearby credential fixture")
        code, summary = self.scan(base=self.base, binary=GITLEAKS_BINARY)
        self.assertEqual(code, 1)
        self.assertGreater(summary["counts_by_rule"].get("generic-api-key", 0), 0)
        self.assertNotIn(credential, json.dumps(summary))
        self.assertNotIn(value, json.dumps(summary))

    def test_real_report_is_private_after_gitleaks_replaces_it(self) -> None:
        (self.root / "leak.txt").write_text(self.synthetic_secret() + "\n")
        self.git("add", "leak.txt")
        self.git("commit", "--quiet", "-m", "Private report fixture")
        original = subprocess.run
        reports: list[Path] = []

        def inspect(command, *args, **kwargs):
            result = original(command, *args, **kwargs)
            if "--report-path" in command:
                report = Path(command[command.index("--report-path") + 1])
                reports.append(report)
                self.assertEqual(stat.S_IMODE(report.stat().st_mode), 0o600)
                self.assertEqual(stat.S_IMODE(report.parent.stat().st_mode), 0o700)
                self.assertIn(self.synthetic_secret(), report.read_text())
            return result

        with patch.object(scanner.subprocess, "run", side_effect=inspect):
            code, _ = self.scan(base=self.base, binary=GITLEAKS_BINARY)
        self.assertEqual(code, 1)
        self.assertEqual(len(reports), 1)
        self.assertFalse(reports[0].exists())

    def test_all_submitted_commits_are_scanned_even_after_deletion(self) -> None:
        path = self.root / "temporary.txt"
        path.write_text(self.synthetic_secret() + "\n", encoding="utf-8")
        self.git("add", "temporary.txt")
        self.git("commit", "--quiet", "-m", "Synthetic leak fixture")
        self.git("rm", "temporary.txt")
        self.git("commit", "--quiet", "-m", "Remove fixture")
        code, summary = self.scan(base=self.base, binary=GITLEAKS_BINARY)
        self.assertEqual(code, 1)
        self.assertGreater(summary["finding_count"], 0)
        self.assertNotIn(self.synthetic_secret(), json.dumps(summary))

    def test_staged_mode_scans_index_not_clean_worktree(self) -> None:
        path = self.root / "staged.txt"
        path.write_text(self.synthetic_secret() + "\n", encoding="utf-8")
        self.git("add", "staged.txt")
        path.write_text("Working copy is clean; index is not.\n", encoding="utf-8")
        code, summary = self.scan(staged=True, binary=GITLEAKS_BINARY)
        self.assertEqual(code, 1)
        self.assertEqual(summary["mode"], "staged")

    def test_inline_allow_and_repo_config_cannot_disable_baseline(self) -> None:
        (self.root / ".gitleaks.toml").write_text(
            "[extend]\nuseDefault = false\n", encoding="utf-8"
        )
        (self.root / "inline.txt").write_text(
            self.synthetic_secret() + " # gitleaks:allow\n", encoding="utf-8"
        )
        self.git("add", ".gitleaks.toml", "inline.txt")
        self.git("commit", "--quiet", "-m", "Synthetic override fixture")
        (self.root / ".gitleaksignore").write_text(
            self.git("rev-parse", "HEAD") + ":inline.txt:github-pat:1\n",
            encoding="utf-8",
        )
        code, summary = self.scan(base=self.base, binary=GITLEAKS_BINARY)
        self.assertEqual(code, 1)
        self.assertGreater(summary["finding_count"], 0)

    def test_initial_staged_commit_is_scanned_without_head(self) -> None:
        initial = self.directory / "initial"
        initial.mkdir()
        subprocess.run(["git", "-C", str(initial), "init", "--quiet"], check=True)
        (initial / "initial.txt").write_text(
            self.synthetic_secret() + "\n", encoding="utf-8"
        )
        subprocess.run(["git", "-C", str(initial), "add", "initial.txt"], check=True)
        code, summary = scanner.scan(
            initial, staged=True, config_path=self.config, binary=GITLEAKS_BINARY
        )
        self.assertEqual((code, summary["status"]), (1, "findings"))

    def test_full_history_finds_other_branch_and_clean_range_passes(self) -> None:
        code, summary = self.scan(base=self.base, binary=GITLEAKS_BINARY)
        self.assertEqual((code, summary["status"]), (0, "clean"))
        self.git("checkout", "--quiet", "-b", "synthetic-other")
        (self.root / "branch.txt").write_text(
            self.synthetic_secret() + "\n", encoding="utf-8"
        )
        self.git("add", "branch.txt")
        self.git("commit", "--quiet", "-m", "Other branch synthetic fixture")
        self.git("checkout", "--quiet", "--detach", self.base)
        code, summary = self.scan(full_history=True, binary=GITLEAKS_BINARY)
        self.assertEqual(code, 1)
        self.assertEqual(summary["mode"], "full_history")

    def test_shallow_full_history_is_explicitly_rejected(self) -> None:
        clone = self.directory / "shallow"
        subprocess.run(
            ["git", "clone", "--quiet", "--depth", "1", self.root.as_uri(), str(clone)],
            check=True,
        )
        with self.assertRaisesRegex(
            scanner.ScanError, "full_history_requires_complete_clone"
        ):
            scanner.scan(
                clone,
                full_history=True,
                config_path=self.config,
                binary=GITLEAKS_BINARY,
            )


if __name__ == "__main__":
    unittest.main()
