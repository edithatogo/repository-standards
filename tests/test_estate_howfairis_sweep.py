"""Offline unit tests for scripts/estate_howfairis_sweep.py."""

from __future__ import annotations

import unittest

from estate_howfairis_sweep import (
    evaluate_fair2,
    evaluate_fair_biors,
    render_markdown_summary,
    run_sweep,
    select_target_repos,
)


class EstateHowfairisSweepTest(unittest.TestCase):
    def _entries(self) -> list[dict]:
        return [
            {"repository": "edithatogo/voiage", "visibility": "public", "archetype": "software", "profile": "python", "support_status": "active"},
            {"repository": "edithatogo/private-lib", "visibility": "private", "archetype": "software", "profile": "python", "support_status": "active"},
            {"repository": "edithatogo/archived-lib", "visibility": "public", "archived": True, "archetype": "software", "profile": "python", "support_status": "active"},
            {"repository": "edithatogo/forked-lib", "visibility": "public", "fork": True, "archetype": "software", "profile": "python", "support_status": "active"},
            {"repository": "edithatogo/template-solo-docs", "visibility": "public", "archetype": "docs-template", "profile": "documentation", "support_status": "active"},
            {"repository": "edithatogo/thesis-latex", "visibility": "public", "archetype": "typesetting-template", "profile": "latex", "support_status": "active"},
            {"repository": "edithatogo/empty-repo", "visibility": "public", "archetype": "empty", "profile": "documentation", "support_status": "active"},
            {"repository": "edithatogo/repository-standards", "visibility": "public", "archetype": "docs-template", "profile": "repository-infrastructure", "support_status": "active"},
            {"repository": "edithatogo/homebrew-mchs", "visibility": "public", "archetype": "docs-template", "profile": "documentation", "support_status": "active"},
            {"repository": "edithatogo/scoop-osf", "visibility": "public", "archetype": "data-config", "profile": "documentation", "support_status": "active"},
            {"repository": "edithatogo/maintenance-enforcement-canary", "visibility": "public", "archetype": "docs-template", "profile": "repository-infrastructure", "support_status": "limited"},
            {"repository": "edithatogo/hermes-gemma-lab", "visibility": "public", "archetype": "software", "profile": "documentation", "support_status": "unsupported"},
            {
                "repository": "edithatogo/NwauCore.jl",
                "visibility": "public",
                "archetype": "software",
                "profile": "documentation",
                "support_status": "active",
                "fair_software": {"enabled": True},
            },
            {"repository": "otherorg/tool", "visibility": "public", "archetype": "software", "profile": "python", "support_status": "active"},
        ]

    def test_select_target_repos_filters_accurately(self) -> None:
        self.assertEqual(
            select_target_repos(self._entries(), owner="edithatogo"),
            ["edithatogo/NwauCore.jl", "edithatogo/voiage"],
        )

    def test_select_target_repos_single_filter(self) -> None:
        self.assertEqual(
            select_target_repos(self._entries(), owner="edithatogo", repo_filter="voiage"),
            ["edithatogo/voiage"],
        )

    def test_evaluate_fair_biors(self) -> None:
        full = evaluate_fair_biors(
            {"LICENSE", "pyproject.toml", "README.md", "CHANGELOG.md", "CITATION.cff", "codemeta.json"},
            has_spdx_license=True,
        )
        self.assertEqual(full["score"], 6)
        partial = evaluate_fair_biors({"README.md", "Cargo.toml"}, has_spdx_license=False)
        self.assertEqual(partial["score"], 2)
        self.assertFalse(partial["checks"]["codemeta_json"])

    def test_evaluate_fair2_na_and_croissant(self) -> None:
        na = evaluate_fair2({"README.md", "pyproject.toml"}, {}, applicable=False)
        self.assertFalse(na["applicable"])
        self.assertIsNone(na["score"])

        doc = '{"@context": {"@vocab": "https://schema.org/", "cr": "http://mlcommons.org/croissant/", "rai": "http://mlcommons.org/croissant/RAI/", "prov": "http://www.w3.org/ns/prov#"}, "qudt:unit": "kg"}'
        res = evaluate_fair2({"croissant.json"}, {"croissant.json": doc}, applicable=True)
        self.assertTrue(res["applicable"])
        self.assertEqual(res["score"], 6)

    def test_evaluate_fair2_requires_schema_org_url_host(self) -> None:
        doc = '{"@context": {"@vocab": "https://example.com/schema.org/dataset"}}'
        res = evaluate_fair2({"croissant.json"}, {"croissant.json": doc}, applicable=True)
        self.assertFalse(res["checks"]["schema_org"])

        doc = '{"@context": {"@vocab": "https://schema.org/dataset"}}'
        res = evaluate_fair2({"croissant.json"}, {"croissant.json": doc}, applicable=True)
        self.assertTrue(res["checks"]["schema_org"])

    def test_run_sweep_limit_and_error_isolation(self) -> None:
        def stub(full_name: str, fair2_applicable: bool = False) -> dict:
            if full_name.endswith("bad"):
                raise RuntimeError("boom")
            return {
                "repository": full_name,
                "url": f"https://github.com/{full_name}",
                "compliance": {"repository": True, "license": True, "registry": False, "citation": True, "checklist": False},
                "score": 3,
                "badge_present": True,
                "badge_matches": True,
                "fair_biors": {"score": 4, "total": 6, "checks": {}},
                "fair2": {"applicable": fair2_applicable, "score": 0 if fair2_applicable else None, "total": 6},
                "error": None,
            }

        results = run_sweep(
            ["edithatogo/good", "edithatogo/bad", "edithatogo/skipped"],
            checker_fn=stub,
            limit=2,
            fair2_map={"edithatogo/good": False, "edithatogo/bad": True},
        )
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["score"], 3)
        self.assertIsNone(results[1]["compliance"])
        self.assertIn("RuntimeError: boom", results[1]["error"])

        md = render_markdown_summary(results)
        self.assertIn("Repositories evaluated: **2**", md)
        self.assertIn("Scored: **1**, Errors: **1**", md)
        self.assertIn("howfairis average: **3.00/5**", md)
        self.assertIn("FAIR-BioRS v2.0.0 automated average: **4.00/6**", md)
        self.assertIn("| edithatogo/good | 3/5 | ● | ● | ○ | ● | ○ | ok | 4/6 | n/a | - |", md)
        self.assertIn("| edithatogo/bad | ERR | - | - | - | - | - | - | - | - | RuntimeError: boom |", md)


if __name__ == "__main__":
    unittest.main()
