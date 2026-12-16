"""Prove native APM pins retain their sources and required deployed assets."""

from __future__ import annotations

import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
PILOT = ROOT / "tooling" / "agent-skills-apm"
TRACKED_PIN = re.compile(
    r"^\s*-\s+([A-Za-z0-9_./-]+)#([0-9a-f]{40})\s+#\s+([A-Za-z0-9_./-]+)\s*$"
)


class AgentSkillsApmTests(unittest.TestCase):
    def setUp(self) -> None:
        self.manifest_text = (PILOT / "apm.yml").read_text(encoding="utf-8")
        self.manifest = yaml.safe_load(self.manifest_text)
        self.lock = yaml.safe_load((PILOT / "apm.lock.yaml").read_text(encoding="utf-8"))

    def test_native_sha_pins_keep_the_tracking_ref_renovate_requires(self) -> None:
        declarations = self.manifest["dependencies"]["apm"]
        pins = [
            match.groups()
            for line in self.manifest_text.splitlines()
            if (match := TRACKED_PIN.fullmatch(line))
        ]
        self.assertEqual(len(pins), len(declarations))
        self.assertEqual(len(pins), 2)
        for source, sha, tracking_ref in pins:
            with self.subTest(source=source):
                self.assertIn(f"{source}#{sha}", declarations)
                self.assertEqual(tracking_ref, "main")

    def test_lock_binds_each_source_subpath_and_full_commit(self) -> None:
        self.assertEqual(self.manifest["targets"], ["codex"])
        self.assertEqual(self.lock["manifest_targets"], ["codex"])
        self.assertEqual(str(self.lock["lockfile_version"]), "4")
        self.assertGreaterEqual(
            tuple(map(int, self.lock["apm_version"].split("."))), (0, 39, 2)
        )
        expected = {}
        for declaration in self.manifest["dependencies"]["apm"]:
            source, sha = declaration.rsplit("#", 1)
            parts = source.split("/")
            expected[("/".join(parts[:2]).casefold(), "/".join(parts[2:]))] = sha
        actual = {}
        for dependency in self.lock["dependencies"]:
            key = (
                dependency["repo_url"].casefold(),
                dependency.get("virtual_path", ""),
            )
            self.assertNotIn(key, actual)
            self.assertEqual(dependency["host"], "github.com")
            self.assertEqual(dependency["resolved_commit"], dependency["resolved_ref"])
            actual[key] = dependency["resolved_commit"]
        self.assertEqual(actual, expected)

    def test_cli_requirement_matches_the_hashed_python_lock(self) -> None:
        selected = (PILOT / "requirements.in").read_text(encoding="utf-8")
        locked = (PILOT / "requirements.txt").read_text(encoding="utf-8")
        pattern = r"(?m)^apm-cli==([^\s]+)"
        self.assertEqual(re.findall(pattern, selected), re.findall(pattern, locked))
        self.assertEqual(len(re.findall(pattern, locked)), 1)
        self.assertIn("--hash=sha256:", locked)
        renovate = json.loads((ROOT / "renovate.json").read_text(encoding="utf-8"))
        cli_versions = [
            rule["constraints"]["apm"]
            for rule in renovate["packageRules"]
            if "apm" in rule.get("matchManagers", []) and "constraints" in rule
        ]
        self.assertEqual(cli_versions, re.findall(pattern, selected))

    def test_deployment_ledger_preserves_support_files_within_the_pilot(self) -> None:
        hashes = {}
        for dependency in self.lock["dependencies"]:
            for name, digest in dependency["deployed_file_hashes"].items():
                path = PurePosixPath(name)
                self.assertFalse(path.is_absolute())
                self.assertNotIn("..", path.parts)
                self.assertEqual(path.parts[:2], (".agents", "skills"))
                self.assertRegex(digest, r"^sha256:[0-9a-f]{64}$")
                hashes[name] = digest
        for name in (
            "ponytail/SKILL.md",
            "ponytail/LICENSE",
            "authentext/SKILL.md",
            "authentext/LICENSE",
            "authentext/package.json",
            "authentext/references/core-patterns.md",
            "authentext/references/technical-protection.md",
            "authentext/scripts/verify-rewrite.js",
            "authentext/scripts/lib/frontier-text.js",
            "authentext/scripts/lib/epistemic-discourse.js",
            "authentext/scripts/lib/reader-contract.js",
            "authentext/scripts/lib/runtime-io.js",
        ):
            with self.subTest(asset=name):
                self.assertIn(f".agents/skills/{name}", hashes)

    @unittest.skipUnless(
        os.environ.get("AGENT_SKILLS_APM_LIVE") == "1",
        "Install the pinned APM pilot, then set AGENT_SKILLS_APM_LIVE=1",
    )
    def test_installed_authentext_accepts_identity_and_blocks_numeric_drift(self) -> None:
        self.assertTrue((PILOT / ".agents/skills/ponytail/SKILL.md").is_file())
        verifier = PILOT / ".agents/skills/authentext/scripts/verify-rewrite.js"
        self.assertTrue(verifier.is_file(), "Run apm install --frozen in the pilot first")
        result = subprocess.run(
            [
                "node",
                "--input-type=module",
                "-e",
                "import { inspectRewrite } from "
                "'./.agents/skills/authentext/scripts/verify-rewrite.js';"
                "const original = 'The service evaluated 17 documents on 2026-12-16.';"
                "console.log(JSON.stringify({"
                "unchanged: inspectRewrite(original, original).passed,"
                "changed: inspectRewrite(original, original.replace('17', '18')).passed"
                "}));",
            ],
            cwd=PILOT,
            text=True,
            capture_output=True,
            timeout=30,
            check=True,
        )
        self.assertEqual(json.loads(result.stdout), {"unchanged": True, "changed": False})


if __name__ == "__main__":
    unittest.main()
