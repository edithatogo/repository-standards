"""Unit tests for scripts/issue_label_triage.py and issue-label-triage.yml."""
from __future__ import annotations

import io
import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch
import urllib.error

import issue_label_triage as ilt

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_PATH = ROOT / ".github" / "workflows" / "issue-label-triage.yml"

EXPECTED_PINS = (
    "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1",
    "actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0",
    "actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2",
)


class IssueLabelClassificationTests(unittest.TestCase):
    def test_bracket_prefixes(self) -> None:
        self.assertEqual(ilt.classify_title("[Scorecard] Remediate edithatogo/voiage findings")[0], ("scorecard",))
        self.assertEqual(ilt.classify_title("[scorecard] lowercase still matches")[0], ("scorecard",))
        self.assertEqual(ilt.classify_title("[Conformance] Prevent duplicate conformance issue trees")[0], ("conformance",))
        self.assertEqual(ilt.classify_title("[Tooling] Python quality and dependency profile")[0], ("tooling",))
        # Bare words without brackets must not match bracket rules.
        self.assertEqual(ilt.classify_title("Discuss scorecard conformance tooling")[0], ())

    def test_frontier_word_boundary_regex(self) -> None:
        for token in ("F01", "F02", "F03", "F04", "F05", "F06", "F07"):
            with self.subTest(token=token):
                labels, _ = ilt.classify_title(f"{token}: bounded policy check")
                self.assertEqual(labels, ("frontier",))
        self.assertEqual(
            ilt.classify_title("F03/F06: bounded local-model pull request integration")[0],
            ("frontier",),
        )
        # Non-matching boundaries and out-of-range tokens.
        for non_match in ("F00: invalid", "F08: future", "F09: future", "F010: too long", "XF01", "F02B", "f03 lower"):
            with self.subTest(title=non_match):
                labels, _ = ilt.classify_title(non_match)
                self.assertNotIn("frontier", labels)

    def test_dependency_dashboard(self) -> None:
        self.assertEqual(ilt.classify_title("Dependency Dashboard")[0], ("dependencies",))
        self.assertEqual(ilt.classify_title("Renovate dependency dashboard")[0], ("dependencies",))

    def test_external_hold_markers(self) -> None:
        cases = (
            "Restore isolated ai-security-offline runner and reconcile pinned reusable workflow consumers",
            "Track Extras fork conflict-observer adoption with fork issues disabled",
            "FAIR research software rollout: remaining exact-head owner and CI holds",
            "Qualify a signed alternative ALint distribution for blocked GitHub action consumers",
            "F01/F03: Enrol public OncoReg-NLP in shared self-maintenance",
        )
        for title in cases:
            with self.subTest(title=title):
                labels, _ = ilt.classify_title(title)
                self.assertIn("external-hold", labels)

        # Multi-label match: F01/F03 + Enrol public -> both frontier and external-hold.
        combined, _ = ilt.classify_title("F01/F03: Enrol public OncoReg-NLP in shared self-maintenance")
        self.assertEqual(combined, ("external-hold", "frontier"))

    def test_taxonomy_label_specs_have_valid_hex_colors(self) -> None:
        self.assertEqual(
            set(ilt.TAXONOMY_LABELS),
            {
                "scorecard",
                "conformance",
                "tooling",
                "documentation",
                "frontier",
                "dependencies",
                "external-hold",
            },
        )
        for name, spec in ilt.TAXONOMY_LABELS.items():
            self.assertEqual(spec.name, name)
            self.assertRegex(spec.color, r"^[0-9a-f]{6}$")
            self.assertTrue(spec.description.strip())

    def test_typesetting_standards_rules(self) -> None:
        cases = (
            (
                "[Typesetting standards] Govern LaTeX and Typst templates",
                ("conformance", "documentation"),
            ),
            (
                "[Typesetting standards] Classify and migrate remaining document repositories",
                ("conformance", "documentation"),
            ),
            (
                "[Typesetting standards] Automate dependency drift and publication safety",
                ("conformance", "dependencies", "documentation"),
            ),
            (
                "[typesetting standards] Pin dependencies with Renovate",
                ("conformance", "dependencies", "documentation"),
            ),
            (
                "[Typesetting standards] Replace Dependabot config for templates",
                ("conformance", "dependencies", "documentation"),
            ),
        )
        for title, expected in cases:
            with self.subTest(title=title):
                labels, _ = ilt.classify_title(title)
                self.assertEqual(labels, expected)

    def test_repository_product_metadata_rules(self) -> None:
        cases = (
            (
                "[Repository product metadata] Standardise identity, citation, rights, versions, and logging",
                ("conformance", "documentation"),
            ),
            (
                "[Repository product metadata] Standardise descriptions, topics, READMEs, and badges",
                ("conformance", "documentation"),
            ),
            (
                "[Repository product metadata] Add and validate citation metadata where warranted",
                ("conformance", "documentation"),
            ),
            (
                "[Repository product metadata] Validate metadata schema across repositories",
                ("conformance", "documentation"),
            ),
            (
                "[Repository product metadata] Resolve licences and third-party rights",
                ("conformance",),
            ),
            (
                "[Repository product metadata] Establish one authoritative version source",
                ("conformance",),
            ),
            (
                "[Repository product metadata] Standardise safe structured logging where warranted",
                ("conformance",),
            ),
            (
                "[Repository product metadata] Operate the scheduled audit and drift backlog",
                ("conformance",),
            ),
        )
        for title, expected in cases:
            with self.subTest(title=title):
                labels, _ = ilt.classify_title(title)
                self.assertEqual(labels, expected)

    def test_continuous_conformance_assurance_innovation_and_provider_rollout(self) -> None:
        cases = (
            (
                "[Continuous conformance] Operate the executable repository registry",
                ("conformance",),
            ),
            (
                "[Continuous conformance] Verify community health baselines across estate",
                ("conformance", "documentation"),
            ),
            (
                "[Assurance] Add repository-specific community health and citation metadata",
                ("conformance", "documentation"),
            ),
            (
                "[Assurance] Verify quarterly control attestations",
                ("conformance",),
            ),
            (
                "[Innovation] Roll out attested policy, quality telemetry and blast-radius gates",
                ("conformance", "tooling"),
            ),
            (
                "[Provider rollout] Activate Codecov and verify real coverage ingestion estate-wide",
                ("conformance", "tooling"),
            ),
            (
                "[Provider rollout] Activate Renovate and safely retire Dependabot estate-wide",
                ("conformance", "dependencies", "tooling"),
            ),
            (
                "[Provider rollout] Enable Renovate preset inheritance",
                ("conformance", "dependencies", "tooling"),
            ),
        )
        for title, expected in cases:
            with self.subTest(title=title):
                labels, _ = ilt.classify_title(title)
                self.assertEqual(labels, expected)

    def test_scientific_ecosystem_and_frontier_tooling_rules(self) -> None:
        self.assertEqual(
            ilt.classify_title("Scientific ecosystem alignment: coordinating track")[0],
            ("conformance",),
        )
        for title in (
            "Complete shared reasoning boundaries, distribution checks and rcagent scanner qualification",
            "Tighten shared reasoning boundaries for local executors",
            "Qualify rcagent release artifacts",
            "Run scanner qualification against benchmark fixtures",
        ):
            with self.subTest(title=title):
                labels, rules = ilt.classify_title(title)
                self.assertEqual(labels, ("frontier", "tooling"))
                self.assertTrue(any(r.startswith("frontier-tooling:") for r in rules))

    def test_negative_controls_zero_false_positives(self) -> None:
        unrelated_titles = (
            "General discussion without taxonomy",
            "Fix broken link in contributing guide",
            "Discuss typesetting standards and repository product metadata",
            "Review continuous conformance, assurance, innovation, and provider rollout notes",
            "Update README, citation guidelines, and community health files",
            "Configure Renovate or Dependabot policy documentation",
            "Scientific ecosystem overview notes",
            "Inspect superrcagent helper script",
            "Add scanner integration test",
            "Shared reasoning notes for design review",
        )
        for title in unrelated_titles:
            with self.subTest(title=title):
                labels, rules = ilt.classify_title(title)
                self.assertEqual(labels, ())
                self.assertEqual(rules, ())

    def test_all_new_rules_emit_only_defined_taxonomy_labels(self) -> None:
        sample_titles = (
            "[Typesetting standards] Automate dependency drift and publication safety",
            "[Repository product metadata] Add and validate citation metadata where warranted",
            "[Continuous conformance] Operate the executable repository registry",
            "[Assurance] Add repository-specific community health and citation metadata",
            "[Innovation] Roll out attested policy, quality telemetry and blast-radius gates",
            "[Provider rollout] Activate Renovate and safely retire Dependabot estate-wide",
            "Scientific ecosystem alignment: coordinating track",
            "Complete shared reasoning boundaries, distribution checks and rcagent scanner qualification",
        )
        for title in sample_titles:
            with self.subTest(title=title):
                labels, _ = ilt.classify_title(title)
                self.assertTrue(labels)
                self.assertTrue(set(labels).issubset(set(ilt.TAXONOMY_LABELS)))

    def test_additive_idempotency_and_pr_closed_skips(self) -> None:
        issues = [
            ilt.IssueInput(number=10, title="[Scorecard] Remediate repo", labels=("bug",)),
            ilt.IssueInput(number=11, title="[Tooling] Already done", labels=("Tooling", "enhancement")),
            ilt.IssueInput(number=12, title="F01/F03: Enrol public repo", labels=("frontier",)),
            ilt.IssueInput(number=13, title="[Conformance] Pull request", is_pull_request=True),
            ilt.IssueInput(number=14, title="[Conformance] Closed issue", state="closed"),
            ilt.IssueInput(number=15, title="General discussion without taxonomy"),
        ]
        records, labels_to_create = ilt.plan_triage(issues, existing_repo_labels=["scorecard", "bug"])
        by_num = {r.number: r for r in records}

        self.assertEqual(by_num[10].action, "add_labels")
        self.assertEqual(by_num[10].missing_labels, ("scorecard",))
        self.assertEqual(by_num[11].action, "already_labeled")
        self.assertEqual(by_num[11].missing_labels, ())
        self.assertEqual(by_num[12].action, "add_labels")
        self.assertEqual(by_num[12].missing_labels, ("external-hold",))
        self.assertEqual(by_num[13].action, "skipped_pull_request")
        self.assertEqual(by_num[14].action, "skipped_closed")
        self.assertEqual(by_num[15].action, "no_match")

        # scorecard already exists in repo; only external-hold needs creation.
        self.assertEqual(labels_to_create, ["external-hold"])

    def test_cli_fixture_dry_run_apply_and_single_issue_filter(self) -> None:
        fixture = {
            "repository": "edithatogo/repository-standards",
            "existing_labels": ["dependencies"],
            "issues": [
                {"number": 101, "title": "Dependency Dashboard", "state": "open", "labels": []},
                {
                    "number": 102,
                    "title": "[Tooling] <script>alert(1)</script> | F05",
                    "state": "open",
                    "labels": [{"name": "enhancement"}],
                },
                {
                    "number": 103,
                    "title": "[Scorecard] Actually a PR",
                    "state": "open",
                    "labels": [],
                    "pull_request": {"url": "https://api.github.com/repos/x/y/pulls/103"},
                },
            ],
        }
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            fixture_path = tmp / "issues.json"
            fixture_path.write_text(json.dumps(fixture), encoding="utf-8")

            dry_json = tmp / "dry.json"
            dry_md = tmp / "dry.md"
            with patch("sys.stdout", new=io.StringIO()):
                rc = ilt.main(
                    [
                        "--fixture-json",
                        str(fixture_path),
                        "--json-out",
                        str(dry_json),
                        "--markdown-out",
                        str(dry_md),
                    ]
                )
            self.assertEqual(rc, 0)
            dry_report = json.loads(dry_json.read_text(encoding="utf-8"))
            self.assertFalse(dry_report["apply"])
            self.assertEqual(dry_report["applied"], [])
            self.assertEqual(dry_report["created_labels"], [])
            self.assertEqual(dry_report["labels_to_create"], ["frontier", "tooling"])
            self.assertEqual(dry_report["counts"]["add_labels"], 2)
            self.assertEqual(dry_report["counts"]["skipped_pull_request"], 1)
            md = dry_md.read_text(encoding="utf-8")
            self.assertNotIn("<script>", md)
            self.assertIn("&lt;script&gt;", md)

            apply_json = tmp / "apply.json"
            with patch("sys.stdout", new=io.StringIO()):
                rc2 = ilt.main(
                    [
                        "--fixture-json",
                        str(fixture_path),
                        "--issue",
                        "102",
                        "--apply",
                        "--json-out",
                        str(apply_json),
                    ]
                )
            self.assertEqual(rc2, 0)
            apply_report = json.loads(apply_json.read_text(encoding="utf-8"))
            self.assertTrue(apply_report["apply"])
            self.assertEqual(apply_report["issue_filter"], 102)
            self.assertEqual(apply_report["created_labels"], ["frontier", "tooling"])
            self.assertEqual(
                apply_report["applied"],
                [{"number": 102, "added_labels": ["frontier", "tooling"], "status": "applied_fixture"}],
            )

    def test_live_apply_is_strictly_additive_and_never_edits_issue_fields(self) -> None:
        secret_token = "ghp_DO_NOT_LEAK_TRIAGE_TOKEN_987654"
        calls: list[tuple[str, str, object]] = []

        def fake_request_json(self_client, url: str, *, method: str = "GET", payload=None):
            calls.append((method, url, payload))
            if method == "GET" and "/labels?" in url:
                return [{"name": "scorecard"}], {}
            if method == "GET" and url.endswith("/issues/42"):
                return {
                    "number": 42,
                    "title": "[Scorecard] F02 enforcement audit",
                    "state": "open",
                    "labels": [{"name": "scorecard"}, {"name": "custom-keep"}],
                }, {}
            if method == "POST" and url.endswith("/repos/edithatogo/repository-standards/labels"):
                # Simulate race where label already exists on creation.
                if payload and payload.get("name") == "frontier":
                    return {"name": "frontier"}, {}
                err = urllib.error.HTTPError(url, 422, "Already Exists", {}, None)
                self.addCleanup(err.close)
                raise err
            if method == "POST" and url.endswith("/issues/42/labels"):
                return [{"name": "scorecard"}, {"name": "custom-keep"}, {"name": "frontier"}], {}
            raise AssertionError(f"Unexpected call: {method} {url} {payload}")

        stdout = io.StringIO()
        with patch.dict("os.environ", {"GH_TOKEN": secret_token}, clear=False), patch.object(
            ilt.GitHubIssueClient, "_request_json", new=fake_request_json
        ), patch("sys.stdout", new=stdout):
            rc = ilt.main(
                [
                    "--repo",
                    "edithatogo/repository-standards",
                    "--issue",
                    "42",
                    "--apply",
                ]
            )
        self.assertEqual(rc, 0)
        raw_out = stdout.getvalue()
        self.assertNotIn(secret_token, raw_out)
        report = json.loads(raw_out)
        self.assertEqual(report["created_labels"], ["frontier"])
        self.assertEqual(
            report["applied"],
            [{"number": 42, "added_labels": ["frontier"], "status": "applied"}],
        )
        # Strictly additive: never PUT, PATCH, or DELETE.
        methods = {m for m, _, _ in calls}
        self.assertTrue(methods.issubset({"GET", "POST"}))

    def test_input_validation(self) -> None:
        with self.assertRaises(ValueError):
            ilt.validate_repo_slug("bad/repo/extra")
        with self.assertRaises(ValueError):
            ilt.parse_issue_number("0")
        with self.assertRaises(ValueError):
            ilt.parse_issue_number("12; echo pwn")
        self.assertIsNone(ilt.parse_issue_number(""))
        self.assertEqual(ilt.parse_issue_number("524"), 524)


class IssueLabelTriageWorkflowContractTests(unittest.TestCase):
    def test_workflow_pins_triggers_and_zizmor_safety(self) -> None:
        raw = WORKFLOW_PATH.read_text(encoding="utf-8")
        for pin in EXPECTED_PINS:
            self.assertIn(pin, raw)
        self.assertIn("types: [opened, edited]", raw)
        self.assertIn("cron: '29 4 * * 1'", raw)
        self.assertIn("persist-credentials: false", raw)
        self.assertIn("ISSUE_NUMBER: ${{ github.event.issue.number }}", raw)
        self.assertIn("github.repository == 'edithatogo/repository-standards'", raw)
        self.assertIn("github.repository_id == '1318044577'", raw)
        self.assertIn("github.event.repository.private == false", raw)
        self.assertIn("github.event_name == 'issues'", raw)
        self.assertIn("github.event_name == 'schedule'", raw)
        self.assertIn("github.run_attempt == 1", raw)
        self.assertIn("inputs.dry_run == false", raw)
        self.assertIn("issues: write", raw)
        audit_section, apply_section = raw.split("  apply:\n", 1)
        self.assertNotIn("github.event_name == 'schedule'", audit_section)
        self.assertIn("inputs.dry_run != false", audit_section)
        self.assertIn("github.event_name == 'schedule'", apply_section)
        self.assertIn("github.run_attempt == 1", apply_section)
        self.assertIn("github.ref == 'refs/heads/main'", apply_section)

        # Ensure no ${{ ... }} expression appears inside any run: block.
        in_run = False
        run_indent = 0
        for line in raw.splitlines():
            stripped = line.lstrip()
            indent = len(line) - len(stripped)
            if stripped.startswith("run:"):
                in_run = True
                run_indent = indent
                self.assertNotIn("${{", stripped, f"Template interpolation in run line: {line}")
                continue
            if in_run:
                if stripped and indent <= run_indent:
                    in_run = False
                else:
                    self.assertNotIn("${{", line, f"Template interpolation inside run block: {line}")

        # Verify every uses: line is pinned to a 40-char lowercase hex SHA.
        for match in re.finditer(r"^\s*-?\s*uses:\s*([^\s#]+)", raw, re.MULTILINE):
            ref = match.group(1)
            self.assertRegex(ref, r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+@[0-9a-f]{40}$")

    def test_workflow_preserves_summary_and_artifacts_on_script_failure(self) -> None:
        raw = WORKFLOW_PATH.read_text(encoding="utf-8")
        # Both audit and apply jobs capture rc, write step summary if non-empty, then exit "$rc".
        self.assertEqual(raw.count("|| rc=$?"), 2)
        self.assertEqual(raw.count('exit "$rc"'), 2)
        self.assertEqual(raw.count('>> "$GITHUB_STEP_SUMMARY"'), 2)
        # Every upload-artifact step must run even after step failure.
        upload_blocks = re.findall(
            r"- name: Upload [^\n]+\n(?:\s+[^\n]+\n){1,4}",
            raw,
        )
        self.assertEqual(len(upload_blocks), 2)
        for block in upload_blocks:
            self.assertIn("actions/upload-artifact@", block)
            self.assertTrue(
                "if: always()" in block or "!cancelled()" in block,
                f"Upload step missing failure-preserving condition:\n{block}",
            )


if __name__ == "__main__":
    unittest.main()
