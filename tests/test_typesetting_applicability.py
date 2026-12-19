"""Mixed document/helper repositories retain applicable executable checks."""

import unittest
from unittest.mock import Mock

import audit_estate_conformance as audit


PROFILES = {
    "profiles": {
        "documentation": {"executable": False, "supply_chain": "none"},
        "latex": {"extends": "documentation"},
        "typst": {"extends": "documentation"},
        "research-paper": {"extends": "documentation"},
        "python": {"executable": True, "supply_chain": "none"},
    },
    "supply_chain_profiles": {"none": []},
}
EXECUTABLE_CONTROLS = {"harness", "verification_receipt", "deterministic_seed"}


def blob(path, *, mode="100644", kind="blob"):
    return {"path": path, "type": kind, "mode": mode, "sha": "b" * 40}


class TypesettingApplicabilityTests(unittest.TestCase):
    def client(self, tree, *, workflow=""):
        client = Mock()
        client.tree.return_value = tree
        client.texts.return_value = [workflow] if workflow else []
        client.get.return_value = []
        return client

    def row(self, tree, *, profile="typst", workflow="", **declarations):
        entry = {
            "repository": "example/document", "default_branch": "main",
            "profile": profile, **declarations,
        }
        return audit.audit_one(
            self.client(tree, workflow=workflow), entry, PROFILES, {"files": []},
        )

    def test_document_profiles_do_not_hide_observed_python_source(self):
        for profile in ("latex", "typst", "research-paper"):
            with self.subTest(profile=profile):
                row = self.row([blob("scripts/contract.py")], profile=profile,
                               codecov={"warranted": False})
                self.assertEqual(row["profile"], profile)
                self.assertTrue(EXECUTABLE_CONTROLS <= set(row["violations"]))
                self.assertEqual(row["execution_applicability"]["python_sources"],
                                 ["scripts/contract.py"])
                self.assertFalse(row["execution_applicability"]["profile_executable"])

    def test_pure_document_starters_keep_document_applicability(self):
        for profile, source in (("latex", "main.tex"), ("typst", "main.typ")):
            with self.subTest(profile=profile):
                row = self.row([blob(source), blob("README.md")], profile=profile,
                               codecov={"warranted": False})
                self.assertFalse(EXECUTABLE_CONTROLS & set(row["violations"]))
                self.assertEqual(row["execution_applicability"]["python_sources"], [])
                self.assertEqual(row["execution_applicability"]["required_controls"], [])

    def test_received_engines_and_other_source_layouts_are_exact_sorted_paths(self):
        tree = [
            blob("scripts/zeta.py", mode="100755"),
            blob("engines/latex/scripts/contract_consumer.py"),
            blob("verify.py"), blob("src/document/validate.py"),
            blob("lib/metadata.py"), blob("docs/conf.py"),
        ]
        row = self.row(tree)
        self.assertEqual(row["execution_applicability"]["python_sources"],
                         sorted(item["path"] for item in tree))
        self.assertTrue(EXECUTABLE_CONTROLS <= set(row["violations"]))

    def test_tests_fixtures_symlinks_and_gitlinks_do_not_claim_python_source(self):
        tree = [
            blob("tests/scripts/verify.py"), blob("scripts/tests/verify.py"),
            blob("fixtures/scripts/verify.py"), blob("scripts/fixtures/verify.py"),
            blob("scripts/test_contract.py"), blob("test_contract.py"),
            blob("conftest.py"), blob("scripts/conftest.py"),
            blob("scripts/__pycache__/cached.py"),
            blob("scripts/link.py", mode="120000"),
            blob("scripts/foreign.py", mode="160000", kind="commit"),
            blob("scripts/directory.py", mode="040000", kind="tree"),
            blob("scripts/notes.py.md"), blob("scripts/metadata.pyi"),
            blob("requirements.txt"), blob("pyproject.toml"),
        ]
        row = self.row(tree)
        self.assertEqual(row["execution_applicability"]["python_sources"], [])
        self.assertFalse(EXECUTABLE_CONTROLS & set(row["violations"]))

    def test_coverage_warranted_applies_without_inferred_provider_success(self):
        row = self.row([], codecov={"warranted": True, "current": "active"})
        self.assertTrue(EXECUTABLE_CONTROLS <= set(row["violations"]))
        self.assertEqual(row["execution_applicability"]["python_sources"], [])
        self.assertTrue(row["execution_applicability"]["coverage_warranted"])
        self.assertFalse(row["controls"]["codeql"])
        self.assertFalse(row["controls"]["codeql_current_analysis"])
        self.assertNotIn("codecov", row["controls"])
        self.assertNotIn("line_coverage_percent", row)
        self.assertEqual(row["execution_applicability"]["assurance"],
                         "source_inventory_and_declarations_not_execution")

    def test_explicit_receipt_requirement_is_not_an_executable_claim(self):
        row = self.row([blob("main.typ")], verification_receipt="required")
        self.assertIn("verification_receipt", row["violations"])
        self.assertNotIn("harness", row["violations"])
        self.assertNotIn("deterministic_seed", row["violations"])
        self.assertEqual(row["execution_applicability"]["required_controls"],
                         ["verification_receipt"])

    def test_profile_specific_receipt_cannot_suppress_observed_source(self):
        row = self.row([blob("scripts/format.py")], verification_receipt="profile_specific")
        self.assertTrue(EXECUTABLE_CONTROLS <= set(row["violations"]))

    def test_executable_profile_retains_its_existing_requirements(self):
        row = self.row([], profile="python", codecov={"warranted": False})
        self.assertTrue(EXECUTABLE_CONTROLS <= set(row["violations"]))
        self.assertTrue(row["execution_applicability"]["profile_executable"])

    def test_missing_coverage_declaration_stays_unknown(self):
        row = self.row([blob("main.typ")])
        self.assertIsNone(row["execution_applicability"]["coverage_warranted"])
        self.assertFalse(row["execution_applicability"]["receipt_required"])

    def test_configuration_presence_is_not_native_execution(self):
        row = self.row([
            blob("scripts/contract.py"), blob("Makefile"),
            blob(".github/workflows/ci.yml"),
        ], workflow="verification-receipt\nrandom_seed: 17\n")
        self.assertFalse(EXECUTABLE_CONTROLS & set(row["violations"]))
        self.assertEqual(row["execution_applicability"]["assurance"],
                         "source_inventory_and_declarations_not_execution")
        self.assertFalse(row["controls"]["codeql_current_analysis"])

    def test_malformed_declarations_do_not_become_positive_observations(self):
        cases = [{"codecov": {"warranted": value}} for value in ("true", 1, [], {})]
        cases.extend([{"codecov": "active"}, {"verification_receipt": True}])
        for declarations in cases:
            with self.subTest(declarations=declarations):
                entry = {"repository": "example/document", "default_branch": "main",
                         "profile": "typst", **declarations}
                row = audit.audit_safely(self.client([]), entry, PROFILES, {"files": []})
                self.assertEqual(row["controls"], {})
                self.assertEqual(row["violations"], ["scan_unavailable"])


class CompleteTreeApplicabilityTests(unittest.TestCase):
    def tree(self, items=None):
        return {"sha": "a" * 40, "truncated": False,
                "tree": [blob("main.typ")] if items is None else items}

    def test_complete_tree_retains_regular_symlink_and_gitlink_metadata(self):
        items = [blob("scripts/verify.py"), blob("link.py", mode="120000"),
                 blob("engine", kind="commit", mode="160000"),
                 blob("scripts", kind="tree", mode="040000")]
        client = audit.GitHub("")
        client.get = Mock(return_value=self.tree(items))
        self.assertEqual(client.tree("example/document", "feature/one"), items)
        client.get.assert_called_once_with(
            "/repos/example/document/git/trees/feature%2Fone?recursive=1",
        )

    def test_complete_empty_tree_remains_distinct_from_unavailable(self):
        client = audit.GitHub("")
        client.get = Mock(return_value=self.tree([]))
        self.assertEqual(client.tree("example/document", "main"), [])

    def test_unavailable_truncated_or_malformed_tree_cannot_prove_absence(self):
        cases = [None, {}, [], {"tree": []}, self.tree(), self.tree(), self.tree()]
        cases[-3]["truncated"] = True
        cases[-2]["truncated"] = "false"
        cases[-1].pop("truncated")
        for value in cases:
            with self.subTest(value=value):
                client = audit.GitHub("")
                client.get = Mock(return_value=value)
                entry = {"repository": "example/document", "default_branch": "main", "profile": "typst"}
                row = audit.audit_safely(client, entry, PROFILES, {"files": []})
                self.assertEqual(row["controls"], {})
                self.assertEqual(row["violations"], ["scan_unavailable"])
                self.assertNotIn("execution_applicability", row)

    def test_ambiguous_or_malformed_entries_are_rejected_before_inventory(self):
        cases = [
            [None], ["private-remote-error-fixture"], [blob("scripts/../verify.py")],
            [blob("/scripts/verify.py")], [blob("scripts//verify.py")],
            [blob("scripts/verify.py\nprivate-remote-error-fixture")],
            [blob("scripts/verify.py"), blob("scripts/verify.py")],
        ]
        for field, value in (("path", None), ("type", "unknown"), ("mode", "100600"),
                             ("sha", "not-a-blob-sha")):
            item = blob("scripts/verify.py")
            item[field] = value
            cases.append([item])
        for items in cases:
            with self.subTest(items=items):
                client = audit.GitHub("")
                client.get = Mock(return_value=self.tree(items))
                entry = {"repository": "example/document", "default_branch": "main", "profile": "typst"}
                row = audit.audit_safely(client, entry, PROFILES, {"files": []})
                self.assertEqual(row["controls"], {})
                self.assertEqual(row["violations"], ["scan_unavailable"])
                self.assertNotIn("private-remote-error-fixture", str(row))


if __name__ == "__main__":
    unittest.main()
