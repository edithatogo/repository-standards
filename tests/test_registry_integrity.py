"""Verify local path, schema, and pin integrity across registry/*.json."""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

import fastjsonschema

from _schema_validation import compile_schema

from model_role_admission import validate_registry as validate_model_roles

ROOT = Path(__file__).resolve().parents[1]
REGISTRY_DIR = ROOT / "registry"

SHA40_RE = re.compile(r"^[0-9a-f]{40}$")
LOCAL_PATH_PREFIXES = (
    ".github/",
    "managed-files/",
    "templates/",
    "scripts/",
    "schemas/",
    "docs/",
    "conductor/",
    "profiles/",
    "registry/",
    "privacy/",
    "security/",
    "../schemas/",
)
LOCAL_PATH_KEYS = {
    "evidence",
    "rollout_evidence",
    "qualification_evidence",
    "attestation_workflow",
    "workflow",
    "path",
    "schema",
    "assessment",
    "classification_assessment",
}


def _reject_duplicate_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def load_json_strict(path: Path) -> object:
    return json.loads(
        path.read_text(encoding="utf-8"),
        object_pairs_hook=_reject_duplicate_keys,
    )


def resolve_repo_path(raw: str, *, base_dir: Path = ROOT) -> Path:
    """Resolve a repository-relative path and fail closed on traversal or absence."""
    candidate = (base_dir / raw).resolve()
    root_resolved = ROOT.resolve()
    if candidate != root_resolved and root_resolved not in candidate.parents:
        raise ValueError(f"Path escapes repository root: {raw}")
    if not candidate.exists():
        raise FileNotFoundError(f"Referenced repository path does not exist: {raw}")
    return candidate


def collect_local_path_references(
    obj: object,
    *,
    key_path: str = "",
    skip_key_paths: set[str] | None = None,
) -> list[tuple[str, str]]:
    """Collect (dotted_key, raw_path) references that point to local repo files."""
    skipped = skip_key_paths or set()
    found: list[tuple[str, str]] = []
    if key_path in skipped:
        return found
    if isinstance(obj, dict):
        for key, value in obj.items():
            child_path = f"{key_path}.{key}" if key_path else key
            if child_path in skipped:
                continue
            if isinstance(value, str):
                if value.startswith(("http://", "https://", "github>")):
                    continue
                if key in LOCAL_PATH_KEYS or value.startswith(LOCAL_PATH_PREFIXES):
                    found.append((child_path, value))
            else:
                found.extend(
                    collect_local_path_references(
                        value,
                        key_path=child_path,
                        skip_key_paths=skipped,
                    )
                )
    elif isinstance(obj, list):
        item_path = f"{key_path}[]"
        if item_path in skipped:
            return found
        for value in obj:
            found.extend(
                collect_local_path_references(
                    value,
                    key_path=item_path,
                    skip_key_paths=skipped,
                )
            )
    return found


class RegistryIntegrityTests(unittest.TestCase):
    def test_all_registry_json_files_parse_without_duplicate_keys(self) -> None:
        files = sorted(REGISTRY_DIR.glob("*.json"))
        self.assertGreaterEqual(len(files), 5)
        for path in files:
            with self.subTest(file=path.name):
                data = load_json_strict(path)
                self.assertIsInstance(data, dict)

    def test_resolve_repo_path_fails_closed_on_missing_or_escaping_paths(self) -> None:
        with self.assertRaises(FileNotFoundError):
            resolve_repo_path(".github/workflows/slsa-verification.yml")
        with self.assertRaises(ValueError):
            resolve_repo_path("../../etc/passwd")

    def test_assurance_controls_local_references_exist(self) -> None:
        doc = load_json_strict(REGISTRY_DIR / "assurance-controls.json")
        self.assertIs(doc["solo_maintainer"], True)
        self.assertEqual(doc["human_approval_required"], 0)

        refs = collect_local_path_references(doc)
        self.assertGreater(len(refs), 0)
        for key_path, raw_path in refs:
            with self.subTest(key=key_path, path=raw_path):
                resolved = resolve_repo_path(raw_path)
                self.assertTrue(
                    resolved.is_file(),
                    f"Expected file for {key_path}: {raw_path}",
                )

        slsa = doc["controls"]["slsa_verification"]
        slsa_path = resolve_repo_path(slsa["evidence"])
        slsa_text = slsa_path.read_text(encoding="utf-8")
        self.assertIn("workflow_call:", slsa_text)
        self.assertIn("slsa-verifier", slsa_text)

        self.assertEqual(slsa["attestation_minting_status"], "held_pending_f05_trust_qualification")
        self.assertIs(slsa["hosted_attestation_verified"], False)
        evidence_path = resolve_repo_path(slsa["workflow"])
        evidence_text = evidence_path.read_text(encoding="utf-8")
        self.assertIn("workflow_call:", evidence_text)
        self.assertIn("artifact-archive-sha256:", evidence_text)
        self.assertNotIn("actions/attest-build-provenance", evidence_text)
        self.assertNotIn("attestations: write", evidence_text)
        self.assertNotIn("id-token: write", evidence_text)

    def test_assurance_controls_privacy_pin_matches_active_manifest(self) -> None:
        doc = load_json_strict(REGISTRY_DIR / "assurance-controls.json")
        privacy = doc["controls"]["privacy_and_secrets"]
        pin = privacy["implementation_commit"]
        self.assertRegex(pin, SHA40_RE)

        manifest = load_json_strict(ROOT / "managed-files/manifest.json")
        privacy_entries = [
            item
            for item in manifest["files"]
            if item["path"] == ".github/workflows/privacy-secrets.yml"
        ]
        self.assertEqual(len(privacy_entries), 1)
        self.assertEqual(pin, privacy_entries[0]["upstream_commit"])

        for workflow_rel in (
            ".github/workflows/privacy-secrets.yml",
            "managed-files/templates/privacy-secrets.yml",
        ):
            workflow_text = (ROOT / workflow_rel).read_text(encoding="utf-8")
            self.assertIn(f"privacy-secrets@{pin}", workflow_text)

        qualification = load_json_strict(
            resolve_repo_path(privacy["qualification_evidence"])
        )
        self.assertEqual(qualification["scanner_action"], pin)

    def test_canaries_registry_references_exist_and_match_workflows_and_profiles(self) -> None:
        canaries = load_json_strict(REGISTRY_DIR / "canaries.json")
        schema = load_json_strict(ROOT / "schemas/canary-registry.schema.json")
        compile_schema(schema)(canaries)

        archetypes = load_json_strict(ROOT / "profiles/archetype-profiles.json")
        valid_profiles = set(archetypes["profiles"])

        for entry in canaries["component_qualifications"]:
            with self.subTest(profile=entry["profile"]):
                self.assertIn(entry["profile"], valid_profiles)
                starter_dir = resolve_repo_path(entry["path"])
                self.assertTrue(starter_dir.is_dir())
                workflow_path = resolve_repo_path(entry["workflow"])
                self.assertTrue(workflow_path.is_file())
                workflow_text = workflow_path.read_text(encoding="utf-8")
                self.assertRegex(
                    workflow_text,
                    rf"(?m)^  {re.escape(entry['job'])}:\s*$",
                )

    def test_repositories_registry_local_paths_schema_and_profiles_are_valid(self) -> None:
        doc = load_json_strict(REGISTRY_DIR / "repositories.json")
        schema_path = resolve_repo_path(doc["schema"], base_dir=REGISTRY_DIR)
        validate_entry = compile_schema(load_json_strict(schema_path))

        archetypes = load_json_strict(ROOT / "profiles/archetype-profiles.json")
        valid_profiles = set(archetypes["profiles"])

        seen_repos: set[str] = set()
        for entry in doc["repositories"]:
            repo = entry["repository"]
            self.assertNotIn(repo, seen_repos, f"Duplicate repository entry: {repo}")
            seen_repos.add(repo)
            validate_entry(entry)
            self.assertIn(entry["profile"], valid_profiles)

        # fair_software.evidence is explicitly repository-local inside each external consumer repo.
        refs = collect_local_path_references(
            doc,
            skip_key_paths={"schema", "repositories[].fair_software.evidence"},
        )
        for key_path, raw_path in refs:
            with self.subTest(key=key_path, path=raw_path):
                resolved = resolve_repo_path(raw_path)
                self.assertTrue(resolved.is_file())

    def test_model_roles_registry_validates_and_has_no_broken_local_paths(self) -> None:
        doc = load_json_strict(REGISTRY_DIR / "model-roles.json")
        validate_model_roles(doc)
        for key_path, raw_path in collect_local_path_references(doc):
            with self.subTest(key=key_path, path=raw_path):
                resolve_repo_path(raw_path)

    def test_product_metadata_baseline_parses_and_has_no_broken_top_level_paths(self) -> None:
        for baseline in sorted(REGISTRY_DIR.glob("product-metadata-baseline-*.json")):
            with self.subTest(file=baseline.name):
                doc = load_json_strict(baseline)
                self.assertIn("repositories", doc)
                self.assertIsInstance(doc["repositories"], list)
                refs = collect_local_path_references(
                    doc,
                    skip_key_paths={"repositories[]"},
                )
                for key_path, raw_path in refs:
                    resolve_repo_path(raw_path)


if __name__ == "__main__":
    unittest.main()
