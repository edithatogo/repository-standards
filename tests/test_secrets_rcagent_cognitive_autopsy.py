"""Exact rcagent static-path reviews with preserved native scanner boundaries."""

from __future__ import annotations

import ast
import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import secrets_scan as scanner
from test_secrets_scan import EXPECTED_REVIEW_REGISTRY_BYTES, GITLEAKS_BINARY

BASE = "3d4e767256101b50d6fdb77b373371a8b70bcce9"
COMMITS = (
    "182320732f032b6329fe8480503995348f48b3ab",
    "9a865c58893d594f38078a90536a9881ba199847",
)
SOURCE_PATH = "evaluation/results/cognitive-autopsy-structured-20261220/hosted.py"
SOURCE_DIGEST = "1f037fa8bff2574830a992bb42a94d436c2a5d12f0963b68c48b23242d9363f1"
VALUE_DIGEST = "5d4b0635759c87444b84388d672b513ad3f936f3477a8b53294e13d03e4926a7"
PRIOR_COUNT = 347
PRIOR_DIGEST = "e641c4ffb5ab629f09f87b0c494789cd3ec3156230fe3403ca724a53dd0c130f"
EXPECTED = {
    (commit, SOURCE_PATH, "generic-api-key", 18, VALUE_DIGEST) for commit in COMMITS
}


class RcagentPathRegistryTests(unittest.TestCase):
    def test_prior_records_and_only_the_two_observed_identities(self):
        records = json.loads(scanner.TRUSTED_REVIEWED_FINDINGS.read_bytes())["findings"]
        prefix = json.dumps(
            records[:PRIOR_COUNT],
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
        )
        self.assertEqual(hashlib.sha256(prefix.encode()).hexdigest(), PRIOR_DIGEST)
        self.assertGreaterEqual(len(records), PRIOR_COUNT + len(EXPECTED))
        actual = {
            identity
            for identity in scanner.load_reviewed_findings()
            if identity[0] in COMMITS
        }
        self.assertEqual(actual, EXPECTED)

    def test_registry_budget_accepts_limit_and_rejects_one_more_byte(self):
        raw = scanner.TRUSTED_REVIEWED_FINDINGS.read_bytes()
        limit = EXPECTED_REVIEW_REGISTRY_BYTES
        self.assertEqual(scanner.MAX_REVIEW_REGISTRY_BYTES, limit)
        self.assertLessEqual(len(raw), limit)
        expected = scanner.load_reviewed_findings()
        with tempfile.TemporaryDirectory(prefix="rcagent-review-budget-") as directory:
            registry = Path(directory) / "reviewed-findings.json"
            registry.write_bytes(raw + b" " * (limit - len(raw)))
            with patch.object(scanner, "TRUSTED_REVIEWED_FINDINGS", registry):
                self.assertEqual(scanner.load_reviewed_findings(), expected)
                registry.write_bytes(registry.read_bytes() + b" ")
                with self.assertRaisesRegex(
                    scanner.ScanError, "^invalid_reviewed_findings$"
                ):
                    scanner.load_reviewed_findings()


@unittest.skipUnless(
    os.environ.get("RCAGENT_COGNITIVE_AUTOPSY_ROOT"),
    "Exact rcagent cognitive-autopsy source was not requested",
)
class RcagentPathNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not GITLEAKS_BINARY:
            raise AssertionError("Requested source canary requires native Gitleaks")
        cls.root = Path(os.environ["RCAGENT_COGNITIVE_AUTOPSY_ROOT"]).resolve()
        if not cls.root.is_dir():
            raise AssertionError("Requested source checkout is unavailable")
        cls.temporary = tempfile.TemporaryDirectory(prefix="rcagent-path-canary-")
        cls.addClassCleanup(cls.temporary.cleanup)
        records = json.loads(scanner.TRUSTED_REVIEWED_FINDINGS.read_bytes())["findings"]
        prior = [
            row
            for row in records
            if (
                row["commit"],
                row["path"],
                row["rule_id"],
                row["line"],
                row["value_sha256"],
            )
            not in EXPECTED
        ]
        old = Path(cls.temporary.name) / "prior-reviewed-findings.json"
        old.write_text(
            json.dumps(
                {"schema_version": 1, "findings": prior},
                separators=(",", ":"),
                ensure_ascii=True,
            )
        )
        old.chmod(0o600)
        cls.observed = []
        cls.baselines = []
        cls.sources = {}
        original = scanner.is_reviewed_nonsecret

        def observe(finding, reviewed, *, enabled):
            if scanner.finding_identity(finding) in EXPECTED:
                cls.observed.append(dict(finding))
            return original(finding, reviewed, enabled=enabled)

        for commit in COMMITS:
            source = scanner.git_bytes(cls.root, "show", commit + ":" + SOURCE_PATH)
            if hashlib.sha256(source).hexdigest() != SOURCE_DIGEST:
                raise AssertionError("Immutable consumer source identity failed")
            cls.sources[commit] = source
            with (
                patch.object(scanner, "TRUSTED_REVIEWED_FINDINGS", old),
                patch.object(scanner, "is_reviewed_nonsecret", observe),
            ):
                cls.baselines.append(
                    scanner.scan(
                        cls.root, base=BASE, head=commit, binary=GITLEAKS_BINARY
                    )
                )

    def test_baseline_native_matches_both_published_occurrences(self):
        observed = [scanner.finding_identity(row) for row in self.observed]
        self.assertEqual(len(observed), 2)
        self.assertEqual(set(observed), EXPECTED)
        for code, summary in self.baselines:
            self.assertEqual(
                (
                    code,
                    summary["detected_finding_count"],
                    summary["reviewed_nonsecret_count"],
                    summary["finding_count"],
                ),
                (1, 1, 0, 1),
            )

    def test_candidate_admits_only_each_exact_native_match(self):
        for commit in COMMITS:
            code, summary = scanner.scan(
                self.root, base=BASE, head=commit, binary=GITLEAKS_BINARY
            )
            self.assertEqual(
                (
                    code,
                    summary["detected_finding_count"],
                    summary["reviewed_nonsecret_count"],
                    summary["finding_count"],
                ),
                (0, 1, 1, 0),
            )
            self.assertEqual(summary["mode"], "commit_range")

    def test_eighteen_exact_identity_and_rejection_controls(self):
        reviewed = scanner.load_reviewed_findings()
        self.assertEqual(len(self.observed), 2)
        count = 0
        for finding in self.observed:
            self.assertTrue(
                scanner.is_reviewed_nonsecret(finding, reviewed, enabled=True)
            )
            count += 1
            replacements = {
                "Commit": "0" * 40,
                "File": finding["File"] + ".unreviewed",
                "RuleID": finding["RuleID"] + "-different",
                "StartLine": finding["StartLine"] + 1,
                "Secret": finding["Secret"] + "-unreviewed",
            }
            for key, replacement in replacements.items():
                changed = dict(finding)
                changed[key] = replacement
                self.assertFalse(
                    scanner.is_reviewed_nonsecret(changed, reviewed, enabled=True),
                    "A changed native finding must remain blocking",
                )
                count += 1
            self.assertFalse(
                scanner.is_reviewed_nonsecret(finding, reviewed, enabled=False)
            )
            count += 1
            missing = {key: value for key, value in finding.items() if key != "Commit"}
            self.assertFalse(
                scanner.is_reviewed_nonsecret(missing, reviewed, enabled=True)
            )
            count += 1
            neighbor = dict(finding)
            neighbor["Secret"] = "synthetic-unreviewed-control"
            self.assertFalse(
                scanner.is_reviewed_nonsecret(neighbor, reviewed, enabled=True)
            )
            count += 1
        self.assertEqual(count, 18)

    def test_native_values_are_static_literals_in_the_public_path_assignment(self):
        for finding in self.observed:
            tree = ast.parse(self.sources[finding["Commit"]])
            assignments = [
                node
                for node in tree.body
                if isinstance(node, ast.Assign)
                and any(
                    isinstance(target, ast.Name) and target.id == "AUTH_PATH"
                    for target in node.targets
                )
            ]
            self.assertEqual(len(assignments), 1)
            self.assertEqual(assignments[0].lineno, 18)
            literals = [
                node.value
                for node in ast.walk(assignments[0].value)
                if isinstance(node, ast.Constant) and isinstance(node.value, str)
            ]
            self.assertTrue(
                finding["Secret"] in literals,
                "The native match must retain its reviewed static-path role",
            )


if __name__ == "__main__":
    unittest.main()
