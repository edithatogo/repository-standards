"""Contract tests for .github/workflows/continuous-publication-canary.yml."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_PATH = ROOT / ".github" / "workflows" / "continuous-publication-canary.yml"
TEMPLATE_CATALOG_PATH = ROOT / ".github" / "workflows" / "template-catalog.yml"
PINNED_USES_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*@[0-9a-f]{40}$")


def _load_yaml(path: Path) -> dict:
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(doc, dict):
        raise TypeError(f"{path} did not parse as a mapping")
    return doc


def _on_block(workflow: dict) -> dict:
    return workflow.get("on", workflow.get(True, {}))


class ContinuousPublicationCanaryWorkflowTests(unittest.TestCase):
    def test_workflow_triggers_permissions_and_pinning(self) -> None:
        raw = WORKFLOW_PATH.read_text(encoding="utf-8")
        wf = _load_yaml(WORKFLOW_PATH)
        self.assertEqual(wf.get("name"), "Continuous publication canary")
        self.assertEqual(wf.get("permissions"), {"contents": "read"})

        on_block = _on_block(wf)
        self.assertIn("workflow_dispatch", on_block)
        self.assertEqual(on_block["pull_request"]["paths"], on_block["push"]["paths"])
        self.assertEqual(on_block["push"]["branches"], ["main"])

        concurrency = wf.get("concurrency")
        self.assertIsInstance(concurrency, dict)
        self.assertTrue(concurrency.get("group"))
        self.assertIs(concurrency.get("cancel-in-progress"), True)

        job = wf["jobs"]["continuous-publication-canary"]
        self.assertEqual(job["permissions"], {"contents": "read"})
        self.assertIsInstance(job["timeout-minutes"], int)
        self.assertLessEqual(job["timeout-minutes"], 30)

        for step in job["steps"]:
            if "uses" in step:
                self.assertRegex(step["uses"], PINNED_USES_RE)
                if step["uses"].startswith("actions/checkout@"):
                    self.assertIs(step["with"]["persist-credentials"], False)
                    self.assertIs(step["with"]["submodules"], True)

        # Ensure Typst and typstyle checksums stay coherent with template-catalog.yml.
        catalog_raw = TEMPLATE_CATALOG_PATH.read_text(encoding="utf-8")
        for var in ("TYPST_SHA256", "TYPSTYLE_SHA256"):
            match_wf = re.search(rf"{var}:\s*([0-9a-f]{{64}})", raw)
            match_cat = re.search(rf"{var}:\s*([0-9a-f]{{64}})", catalog_raw)
            self.assertIsNotNone(match_wf, f"missing {var} in canary workflow")
            self.assertIsNotNone(match_cat, f"missing {var} in template-catalog.yml")
            self.assertEqual(match_wf.group(1), match_cat.group(1))

    def test_workflow_exercises_native_tools_and_is_strictly_non_deploying(self) -> None:
        raw = WORKFLOW_PATH.read_text(encoding="utf-8")
        for required in (
            "--creation-timestamp 0",
            "brief-1.pdf",
            "brief-2.pdf",
            "cmp ",
            "typstyle --check",
            "markdownlint-cli2",
            "front_matter_title",
            "cpub-astro-site",
            "ASTRO_TELEMETRY_DISABLED=1",
            "npm audit --prefix",
            "--features html --format html",
            '"typst_html_reproducible": True',
            '"typst_html_sha256": typst_html_sha256',
            '"astro_site_build_passed": True',
            '"astro_reproducible": True',
            '"astro_index_html_sha256": astro_index_sha256',
            "conductor_runtime._publication_profile_errors",
            "sync_conductor_views.audit_conductor",
            '"deployment_performed": False',
            '"write_authorized": False',
            '"release_authorized": False',
            '"scientific_acceptance_inferred": False',
        ):
            self.assertIn(required, raw)

        # Must never invoke deployment or publication authority actions.
        for forbidden in (
            "actions/deploy-pages",
            "gh-pages",
            "pages: write",
            "id-token: write",
            "contents: write",
            "attestations: write",
        ):
            self.assertNotIn(forbidden, raw)

    def test_astro_fixture_manifest_is_exact_pinned(self) -> None:
        import json

        astro_dir = ROOT / "tests" / "fixtures" / "continuous-publication" / "astro-site"
        pkg_path = astro_dir / "package.json"
        lock_path = astro_dir / "package-lock.json"
        self.assertTrue(pkg_path.is_file())
        self.assertTrue(lock_path.is_file())
        pkg = json.loads(pkg_path.read_text(encoding="utf-8"))
        self.assertIs(pkg.get("private"), True)
        astro_version = pkg.get("dependencies", {}).get("astro", "")
        self.assertRegex(astro_version, r"^\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
