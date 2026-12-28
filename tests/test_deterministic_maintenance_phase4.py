"""Verification tests for deterministic_maintenance_hardening_20261228 Phase 4 (NAS local)."""

from __future__ import annotations

import hashlib
import pathlib
import unittest

REPO = pathlib.Path(__file__).resolve().parent.parent
TOOLCHAIN_BIN = pathlib.Path("/Volume1/Toolchains/bin")
LOCAL_SKILL = pathlib.Path("/var/lib/hermesagent/hermes/skills/github-estate-maintenance/SKILL.md")

REQUIRED_CORE_BINARIES = (
    "actionlint",
    "zizmor",
    "gitleaks",
    "opengrep",
    "syft",
    "grype",
    "ruff",
    "ast-grep",
    "typos",
    "prek",
)


def _sha256(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class TestDeterministicMaintenancePhase4(unittest.TestCase):
    @unittest.skipUnless(TOOLCHAIN_BIN.is_dir(), "Not running on pleiadesnas")
    def test_required_core_toolchain_binaries_present(self) -> None:
        missing = [name for name in REQUIRED_CORE_BINARIES if not (TOOLCHAIN_BIN / name).exists()]
        self.assertEqual(missing, [], f"Missing core binaries in {TOOLCHAIN_BIN}: {missing}")

    @unittest.skipUnless(LOCAL_SKILL.is_file(), "Local Hermes skill not present")
    def test_github_estate_maintenance_skill_parity(self) -> None:
        repo_skill = REPO / "skills" / "github-estate-maintenance" / "SKILL.md"
        self.assertTrue(repo_skill.is_file(), "Missing repo skills/github-estate-maintenance/SKILL.md")
        self.assertEqual(_sha256(repo_skill), _sha256(LOCAL_SKILL))


if __name__ == "__main__":
    unittest.main()
