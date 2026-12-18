"""Deterministic gate for GitHub Actions SHA pin coherence and Renovate rules."""

from __future__ import annotations

from collections import defaultdict
import json
from pathlib import Path
import re
import unittest

import yaml

from agent_preflight import action_pin_targets


ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS_DIR = ROOT / ".github" / "workflows"
RENOVATE_CONFIG = ROOT / "renovate.json"

HEX_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
PINNED_USES_RE = re.compile(
    r"^(?P<action>[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*)@(?P<sha>[0-9a-f]{40})$"
)

# Minimal, documented allowlist strictly for excluded workflow files owned by
# concurrent open PRs (#494, #495) or offline-image qualification (#490) that
# still carry a prior verified SHA. Entries allow either the exact legacy SHA
# below or convergence to the repository canonical SHA once those PRs land.
EXCLUDED_LEGACY_PINS: dict[tuple[str, str], tuple[str, str]] = {
    ("offline-image-qualification.yml", "actions/setup-node"): (
        "820762786026740c76f36085b0efc47a31fe5020",
        "Excluded to avoid offline image rebuilds / PR #490",
    ),
    ("offline-image-qualification.yml", "actions/setup-python"): (
        "5fda3b95a4ea91299a34e894583c3862153e4b97",
        "Excluded to avoid offline image rebuilds / PR #490",
    ),
    ("offline-image-qualification.yml", "actions/upload-artifact"): (
        "043fb46d1a93c77aae656e7c1c64a875d1fc6a0a",
        "Excluded to avoid offline image rebuilds / PR #490",
    ),
    ("offline-image-qualification.yml", "astral-sh/setup-uv"): (
        "d0cc045d04ccac9d8b7881df0226f9e82c39688e",
        "Excluded to avoid offline image rebuilds / PR #490",
    ),
    ("reusable-ai-sec-dapane.yml", "actions/setup-node"): (
        "820762786026740c76f36085b0efc47a31fe5020",
        "Excluded to avoid offline image rebuilds / PR #490",
    ),
    ("reusable-ai-sec-dapane.yml", "actions/setup-python"): (
        "5fda3b95a4ea91299a34e894583c3862153e4b97",
        "Excluded to avoid offline image rebuilds / PR #490",
    ),
    ("reusable-ai-sec-dapane.yml", "actions/upload-artifact"): (
        "043fb46d1a93c77aae656e7c1c64a875d1fc6a0a",
        "Excluded to avoid offline image rebuilds / PR #490",
    ),
    ("reusable-ai-sec-dapane.yml", "astral-sh/setup-uv"): (
        "d0cc045d04ccac9d8b7881df0226f9e82c39688e",
        "Excluded to avoid offline image rebuilds / PR #490",
    ),
    ("reusable-ai-sec-pipeline.yml", "actions/setup-node"): (
        "820762786026740c76f36085b0efc47a31fe5020",
        "Excluded to avoid offline image rebuilds / PR #490",
    ),
    ("reusable-ai-sec-pipeline.yml", "actions/upload-artifact"): (
        "043fb46d1a93c77aae656e7c1c64a875d1fc6a0a",
        "Excluded to avoid offline image rebuilds / PR #490",
    ),
    ("reusable-ai-sec-pipeline.yml", "astral-sh/setup-uv"): (
        "d0cc045d04ccac9d8b7881df0226f9e82c39688e",
        "Excluded to avoid offline image rebuilds / PR #490",
    ),
    ("opengrep-explicit-targets-canary.yml", "actions/setup-python"): (
        "5fda3b95a4ea91299a34e894583c3862153e4b97",
        "Excluded: owned by open PR #494",
    ),
    ("policy-gate.yml", "step-security/harden-runner"): (
        "1d88384fd173af6ecb012dfd0264a306b711241a",
        "Excluded: owned by open PR #495",
    ),
    ("local-integration-model-benchmark.yml", "step-security/harden-runner"): (
        "1d88384fd173af6ecb012dfd0264a306b711241a",
        "Coupled by tests/test_integration_model_hold.py to excluded policy-gate.yml (PR #495)",
    ),
    ("zizmor.yml", "step-security/harden-runner"): (
        "1d88384fd173af6ecb012dfd0264a306b711241a",
        "Excluded: owned by open PR #494",
    ),
}


def iter_workflow_files(workflows_dir: Path = WORKFLOWS_DIR) -> list[Path]:
    return sorted(
        path
        for path in workflows_dir.iterdir()
        if path.is_file() and path.suffix in {".yml", ".yaml"}
    )


def extract_uses_references(workflow_name: str, document: dict) -> list[tuple[str, str, object]]:
    """Read only executable uses slots in workflows and composite actions."""
    references: list[tuple[str, str, object]] = []

    def add_steps(prefix: str, steps: object) -> None:
        if isinstance(steps, list):
            for idx, step in enumerate(steps):
                if isinstance(step, dict) and "uses" in step:
                    references.append((workflow_name, f"{prefix}.steps[{idx}]", step["uses"]))

    runs = document.get("runs")
    if isinstance(runs, dict):
        add_steps("runs", runs.get("steps"))
    jobs = document.get("jobs")
    if not isinstance(jobs, dict):
        return references
    for job_id, job in jobs.items():
        if not isinstance(job, dict):
            continue
        if "uses" in job:
            references.append((workflow_name, f"jobs.{job_id}", job["uses"]))
        add_steps(f"jobs.{job_id}", job.get("steps"))
    return references


def evaluate_pin_coherence(
    references: list[tuple[str, str, object]],
    legacy_allowlist: dict[tuple[str, str], tuple[str, str]] = EXCLUDED_LEGACY_PINS,
) -> tuple[list[str], dict[str, dict[str, list[str]]]]:
    """Validate SHA pinning and cross-workflow coherence for all non-local uses."""
    invalid_pins: list[str] = []
    action_shas: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))

    for workflow_name, location, raw_uses in references:
        if not isinstance(raw_uses, str) or not raw_uses.strip():
            invalid_pins.append(f"{workflow_name} ({location}): empty or non-string uses={raw_uses!r}")
            continue
        if raw_uses.startswith("./"):
            continue
        match = PINNED_USES_RE.fullmatch(raw_uses)
        if not match:
            invalid_pins.append(f"{workflow_name} ({location}): unpinned or malformed uses={raw_uses!r}")
            continue
        action = match.group("action")
        sha = match.group("sha")
        allowed = legacy_allowlist.get((workflow_name, action))
        if allowed is not None and sha == allowed[0]:
            continue
        action_shas[action][sha].append(f"{workflow_name}:{location}")

    drifted = {
        action: dict(shas)
        for action, shas in sorted(action_shas.items())
        if len(shas) > 1
    }
    return invalid_pins, drifted


class WorkflowPinCoherenceTests(unittest.TestCase):
    def _collect_repo_references(self) -> list[tuple[str, str, object]]:
        workflow_files = iter_workflow_files()
        self.assertGreater(len(workflow_files), 0, "Expected workflow files in .github/workflows")
        all_refs: list[tuple[str, str, object]] = []
        for path in workflow_files:
            document = yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
            self.assertIsInstance(document, dict, f"{path.name} did not parse to a YAML mapping")
            all_refs.extend(extract_uses_references(path.name, document))
        return all_refs

    def test_allowlist_entries_are_well_formed_and_minimal(self) -> None:
        workflow_names = {path.name for path in iter_workflow_files()}
        for (workflow_name, action), (sha, reason) in EXCLUDED_LEGACY_PINS.items():
            with self.subTest(workflow=workflow_name, action=action):
                self.assertIn(workflow_name, workflow_names)
                self.assertRegex(sha, HEX_SHA_RE)
                self.assertTrue(reason.strip())

    def test_all_non_local_workflow_uses_are_pinned_to_40_char_lowercase_hex_sha(self) -> None:
        references = self._collect_repo_references()
        invalid_pins, _ = evaluate_pin_coherence(references)
        self.assertEqual(
            invalid_pins,
            [],
            "Found non-local workflow uses not pinned to a 40-char lowercase hex SHA:\n"
            + "\n".join(invalid_pins),
        )

    def test_repository_composite_steps_use_immutable_pins(self) -> None:
        # Published composites have independent release histories, not one workflow SHA.
        paths = action_pin_targets(ROOT)
        self.assertTrue(paths)
        for path in paths:
            name = path.relative_to(ROOT).as_posix()
            with self.subTest(action=name):
                self.assertFalse(path.is_symlink(), "Link in local action tree")
                self.assertTrue(path.is_file(), "Expected regular action manifest")
                action = yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
                refs = extract_uses_references(name, action)
                invalid, _ = evaluate_pin_coherence(refs, legacy_allowlist={})
                self.assertEqual(invalid, [])

    def test_composite_pin_check_reads_steps_not_inputs_or_shell_text(self) -> None:
        name = ".github/actions/nested/example/action.yaml"
        document = {
            "runs": {"using": "composite", "steps": [
                {"uses": "actions/checkout@main"},
                {"uses": "./local", "with": {"uses": "ignored@main"}},
                {"run": "echo 'uses: ignored@main'"},
                {"uses": "actions/setup-python@" + "a" * 40},
            ]}
        }
        refs = extract_uses_references(name, document)
        self.assertEqual(len(refs), 3)
        invalid, _ = evaluate_pin_coherence(refs, legacy_allowlist={})
        self.assertEqual(len(invalid), 1)
        self.assertIn(f"{name} (runs.steps[0])", invalid[0])
        self.assertIn("actions/checkout@main", invalid[0])

    def test_all_unified_actions_converge_to_single_canonical_sha(self) -> None:
        references = self._collect_repo_references()
        invalid_pins, drifted = evaluate_pin_coherence(references)
        self.assertEqual(invalid_pins, [])
        self.assertEqual(
            drifted,
            {},
            "Found drifted GitHub Action SHAs across workflows:\n"
            + json.dumps(drifted, indent=2, sort_keys=True),
        )

    def test_validator_rejects_mutable_refs_uppercase_shas_and_unallowlisted_drift(self) -> None:
        canonical = "a" * 40
        drifted_sha = "b" * 40
        invalid_pins, drifted = evaluate_pin_coherence(
            [
                ("a.yml", "jobs.t.steps[0]", "actions/checkout@v7"),
                ("b.yml", "jobs.t.steps[0]", "actions/checkout@main"),
                ("c.yml", "jobs.t.steps[0]", f"actions/checkout@{'A' * 40}"),
                ("d.yml", "jobs.t.steps[0]", "docker://alpine:3.20"),
                ("e.yml", "jobs.t.steps[0]", "./.github/actions/local"),
                ("f.yml", "jobs.t.steps[0]", f"actions/setup-python@{canonical}"),
                ("g.yml", "jobs.t.steps[0]", f"actions/setup-python@{drifted_sha}"),
            ],
            legacy_allowlist={},
        )
        self.assertEqual(len(invalid_pins), 4)
        self.assertEqual(set(drifted), {"actions/setup-python"})
        self.assertEqual(set(drifted["actions/setup-python"]), {canonical, drifted_sha})

        # Allowlist permits only the exact recorded legacy SHA for the named workflow.
        allowlist = {("legacy.yml", "actions/setup-python"): (drifted_sha, "excluded")}
        _, drifted_ok = evaluate_pin_coherence(
            [
                ("main.yml", "jobs.t.steps[0]", f"actions/setup-python@{canonical}"),
                ("legacy.yml", "jobs.t.steps[0]", f"actions/setup-python@{drifted_sha}"),
            ],
            legacy_allowlist=allowlist,
        )
        self.assertEqual(drifted_ok, {})

        third_sha = "c" * 40
        _, drifted_bad = evaluate_pin_coherence(
            [
                ("main.yml", "jobs.t.steps[0]", f"actions/setup-python@{canonical}"),
                ("legacy.yml", "jobs.t.steps[0]", f"actions/setup-python@{third_sha}"),
            ],
            legacy_allowlist=allowlist,
        )
        self.assertEqual(set(drifted_bad["actions/setup-python"]), {canonical, third_sha})

    def test_renovate_groups_github_actions_and_preserves_security_automerge_holds(self) -> None:
        config = json.loads(RENOVATE_CONFIG.read_text(encoding="utf-8"))
        self.assertIn("github>edithatogo/renovate-config", config.get("extends", []))

        rules = config.get("packageRules", [])
        self.assertIsInstance(rules, list)

        ga_rules = [
            rule
            for rule in rules
            if rule.get("matchManagers") == ["github-actions"]
            and rule.get("groupName") == "github-actions"
        ]
        self.assertEqual(
            len(ga_rules),
            1,
            "renovate.json must contain an atomic github-actions grouping rule",
        )
        ga_rule = ga_rules[0]
        self.assertTrue(ga_rule.get("enabled", True))
        self.assertNotIn("automerge", ga_rule)
        self.assertNotIn("platformAutomerge", ga_rule)

        conductor_matches = [
            (idx, rule)
            for idx, rule in enumerate(rules)
            if rule.get("matchManagers") == ["git-submodules"]
            and rule.get("matchDepNames") == [".repo-tools/conductor"]
        ]
        self.assertEqual(len(conductor_matches), 1)
        conductor_idx, conductor_rule = conductor_matches[0]
        self.assertIs(conductor_rule.get("automerge"), False)
        self.assertIs(conductor_rule.get("platformAutomerge"), False)
        # This installation follows published releases through its lock, rather
        # than accepting a competing branch-tip submodule update.
        self.assertIs(conductor_rule.get("enabled"), False)
        self.assertNotIn("matchUpdateTypes", conductor_rule)
        release_rules = [
            rule for rule in rules
            if rule.get("matchManagers") == ["custom.regex"]
            and rule.get("matchPackageNames") == ["gemini-cli-extensions/conductor"]
        ]
        self.assertEqual(len(release_rules), 1)
        self.assertTrue(release_rules[0].get("enabled", True))
        self.assertIs(release_rules[0].get("automerge"), False)
        self.assertIs(release_rules[0].get("platformAutomerge"), False)

        for reviewed_path in (
            "security/offline-ai/provision/gitleaks-reviewed/**",
            "security/offline-ai/provision/promptfoo/**",
        ):
            with self.subTest(reviewed_path=reviewed_path):
                matches = [
                    (idx, rule)
                    for idx, rule in enumerate(rules)
                    if rule.get("matchFileNames") == [reviewed_path]
                ]
                self.assertEqual(len(matches), 1)
                hold_idx, hold_rule = matches[0]
                self.assertIs(hold_rule.get("automerge"), False)
                self.assertIs(hold_rule.get("platformAutomerge"), False)
                self.assertTrue(hold_rule.get("enabled", True))
                self.assertNotIn("matchUpdateTypes", hold_rule)
                for later in rules[hold_idx + 1 :]:
                    if "automerge" in later:
                        self.assertIs(later["automerge"], False)
                    if "platformAutomerge" in later:
                        self.assertIs(later["platformAutomerge"], False)

        for later in rules[conductor_idx + 1 :]:
            if "automerge" in later:
                self.assertIs(later["automerge"], False)
            if "platformAutomerge" in later:
                self.assertIs(later["platformAutomerge"], False)


if __name__ == "__main__":
    unittest.main()
