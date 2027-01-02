"""Received policy applicability using inert observations and ordinary files."""
from __future__ import annotations

import ast
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import unittest
from unittest import mock

import security_opengrep as opengrep
import security_opengrep_admissions as admissions


class AdmissionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="inert-admission-")
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.root = self.directory / "consumer"
        self.root.mkdir()
        self.git("init", "-q")
        self.git("config", "user.name", "Inert fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.put("app.py", "value = 1\n")
        self.put("other.py", "value = 2\n")
        self.put("caller.yml", "name: ordinary fixture\n")
        self.git("commit", "-qm", "Inert input")
        self.expected = {
            "engine": {"name": "opengrep", "version": "1.33.1", "sha256": "1" * 64},
            "rules": {"manifest_sha256": "2" * 64, "effective_sha256": "3" * 64},
            "producer_config_sha256": "4" * 64}
        self.finding = {"check_id": "inert.rule", "path": "app.py", "start": {"line": 1},
                        "extra": {"severity": "WARNING", "message": "PRIVATE_INERT_MESSAGE"}}
        entry = {"path": "app.py", "finding_sha256": admissions.review.native_finding_sha256(self.finding),
                 "rule_id": "inert.rule", "severity": "WARNING", "source_sha256": self.digest("app.py"),
                 "prerequisites": [{"path": "caller.yml", "sha256": self.digest("caller.yml")}],
                 "inventory_prerequisites": [], "reason": "Specific inert source-context decision.",
                 "review_url": "https://github.com/example/fixture/pull/1#issue-1"}
        self.consumer = {"repository": "example/fixture", "repository_id": 123, "source_path": ".",
                         "review_source": {"commit": self.git("rev-parse", "HEAD").decode().strip(),
                                           "inventory_sha256": "5" * 64, "native_findings": 1,
                                           "in_scope_findings": 1, "review_url": entry["review_url"]},
                         "findings": [entry]}
        self.document = {"schema_version": 1, "qualification": self.expected, "consumers": [self.consumer]}
        self.catalogue = self.directory / "producer-catalogue.json"

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.root, capture_output=True, check=True).stdout

    def put(self, name, content):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        self.git("add", "--", name)
        return path

    def digest(self, name):
        return hashlib.sha256((self.root / name).read_bytes()).hexdigest()

    def load(self, document=None, **changes):
        self.catalogue.write_text(json.dumps(self.document if document is None else document))
        expected = hashlib.sha256(self.catalogue.read_bytes()).hexdigest()
        context = {"expected": self.expected, "repository": "example/fixture",
                   "repository_id": 123, "source": "."}
        context.update(changes)
        return admissions.load_catalogue(self.catalogue, expected, **context)

    def match(self, findings=None, consumer=None, targets=None):
        return admissions.match_admissions(
            self.root, self.consumer if consumer is None else consumer,
            {"results": [self.finding] if findings is None else findings},
            targets=["app.py", "other.py"] if targets is None else targets,
            run_process=opengrep.run_bounded, deadline=time.monotonic() + 10)

    def test_catalogue_requires_exact_producer_identity_and_explicit_consumer(self):
        self.assertEqual(self.load(), self.consumer)
        for change in ({"repository": "different/consumer"}, {"repository_id": 124},
                       {"repository_id": True}, {"source": "src"},
                       {"expected": dict(self.expected, producer_config_sha256="9" * 64)}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.load(**change)
        wrong_digest = "0" * 64
        with self.assertRaises(ValueError):
            admissions.load_catalogue(self.catalogue, wrong_digest, expected=self.expected,
                                      repository="example/fixture", repository_id=123, source=".")

    def test_malformed_duplicate_and_unbounded_decisions_fail(self):
        changes = [
            ("approved", True), ("severity", "INFO"), ("path", "../app.py"),
            ("finding_sha256", "*"), ("reason", " "), ("review_url", "https://example.invalid/review"),
            ("prerequisites", [{"path": "caller.yml", "sha256": "0"}]),
            ("inventory_prerequisites", [{"scope": ".", "kind": "unsupported", "sha256": "1" * 64}])]
        for key, value in changes:
            document = copy.deepcopy(self.document)
            document["consumers"][0]["findings"][0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.load(document)
        document = copy.deepcopy(self.document)
        document["consumers"].append(copy.deepcopy(document["consumers"][0]))
        with self.assertRaises(ValueError):
            self.load(document)
        with mock.patch.object(admissions, "MAX_BYTES", 8), self.assertRaises(ValueError):
            self.load()

    def test_catalogue_aliases_and_duplicate_json_fields_fail(self):
        self.load()
        alias = self.directory / "alias.json"
        alias.symlink_to(self.catalogue)
        identity = hashlib.sha256(self.catalogue.read_bytes()).hexdigest()
        context = dict(expected=self.expected, repository="example/fixture", repository_id=123, source=".")
        with self.assertRaises(ValueError):
            admissions.load_catalogue(alias, identity, **context)
        self.catalogue.write_text('{"schema_version":1,"schema_version":1}')
        identity = hashlib.sha256(self.catalogue.read_bytes()).hexdigest()
        with self.assertRaises(ValueError):
            admissions.load_catalogue(self.catalogue, identity, **context)

    def test_exact_admission_retains_native_observation_and_ignores_unrelated_edit(self):
        original = copy.deepcopy(self.finding)
        counts, receipt = self.match()
        self.assertEqual(counts, [1])
        self.assertEqual(receipt, {"applied_admissions": 1, "inactive_admissions": 0})
        self.put("other.py", "value = 3\n")
        self.assertEqual(self.match(), (counts, receipt))
        self.assertEqual(self.finding, original)
        encoded = json.dumps(receipt)
        for private in ("PRIVATE_INERT_MESSAGE", "app.py", self.consumer["findings"][0]["finding_sha256"]):
            self.assertNotIn(private, encoded)

    def test_changed_finding_file_or_prerequisite_leaves_finding_unresolved(self):
        for name in ("app.py", "caller.yml"):
            original = (self.root / name).read_text()
            self.put(name, original + "# ordinary source update\n")
            with self.subTest(path=name):
                self.assertEqual(self.match(), ([0], {"applied_admissions": 0, "inactive_admissions": 1}))
            self.put(name, original)

    def test_unstaged_or_missing_relevant_context_is_incomplete(self):
        original = (self.root / "caller.yml").read_text()
        (self.root / "caller.yml").write_text(original + "# unstaged\n")
        with self.assertRaises(ValueError):
            self.match()
        self.put("caller.yml", original)
        self.git("rm", "-q", "caller.yml")
        with self.assertRaises(ValueError):
            self.match()

    def test_new_and_metadata_changed_findings_do_not_inherit_decisions(self):
        second = copy.deepcopy(self.finding)
        second["extra"]["message"] = "DIFFERENT_INERT_MESSAGE"
        self.assertEqual(self.match([self.finding, second])[0], [1, 0])
        self.assertEqual(self.match([second])[0], [0])
        with self.assertRaises(ValueError):
            self.match([self.finding, self.finding])

    def test_fixed_or_removed_observation_leaves_history_inactive(self):
        self.git("rm", "-q", "app.py")
        counts, receipt = self.match([], targets=["other.py"])
        self.assertEqual(counts, [])
        self.assertEqual(receipt, {"applied_admissions": 0, "inactive_admissions": 1})

    def test_inventory_prerequisite_invalidates_new_caller_inventory(self):
        reader = admissions.ContextReader(self.root, opengrep.run_bounded, time.monotonic() + 10)
        identity = reader.inventory_digest(".", "python")
        consumer = copy.deepcopy(self.consumer)
        consumer["findings"][0]["inventory_prerequisites"] = [{"scope": ".", "kind": "python", "sha256": identity}]
        self.assertEqual(self.match(consumer=consumer)[0], [1])
        self.put("additional.py", "value = 4\n")
        self.assertEqual(self.match(consumer=consumer, targets=["additional.py", "app.py", "other.py"])[0], [0])

    def test_target_coverage_equals_canonical_enrolled_scope(self):
        for targets in ([], ["app.py"], ["app.py", "missing.py", "other.py"]):
            with self.subTest(targets=targets), self.assertRaises(ValueError):
                self.match(targets=targets)
        self.put("src/nested.py", "value = 9\n")
        reader = admissions.ContextReader(self.root, opengrep.run_bounded, time.monotonic() + 10)
        reader.check_targets(["src/nested.py"], "src")
        with self.assertRaises(ValueError):
            reader.check_targets(["app.py", "src/nested.py"], "src")

    def test_context_is_bounded_and_rechecked_with_literal_offline_git(self):
        calls = []
        def run(*args, **kwargs):
            calls.append((args, kwargs))
            return opengrep.run_bounded(*args, **kwargs)
        with mock.patch.dict(os.environ, {"GIT_CONFIG_COUNT": "inert-untrusted-setting"}):
            reader = admissions.ContextReader(self.root, run, time.monotonic() + 10)
            reader.file_digest("app.py")
        for args, kwargs in calls:
            self.assertIn("--no-replace-objects", args[0])
            self.assertIn("--no-lazy-fetch", args[0])
            self.assertNotIn("GIT_CONFIG_COUNT", kwargs["env"])
            self.assertLessEqual(kwargs["timeout"], 30)
        self.put("app.py", "value = 5\n")
        with self.assertRaises(ValueError):
            reader.recheck()
        with mock.patch.object(admissions.review, "MAX_FILE_BYTES", 8), self.assertRaises(ValueError):
            self.match()

    def test_inventory_scope_requires_a_physical_directory(self):
        reader = admissions.ContextReader(self.root, opengrep.run_bounded, time.monotonic() + 10)
        (self.root / "alias").symlink_to(self.root, target_is_directory=True)
        for scope in ("app.py", "absent", "alias"):
            with self.subTest(scope=scope), self.assertRaises((ValueError, OSError)):
                reader.inventory_digest(scope, "python")

    def test_inventory_cache_preserves_deadline_and_final_context_recheck(self):
        reader = admissions.ContextReader(self.root, opengrep.run_bounded, time.monotonic() + 10)
        with mock.patch.object(reader, "file_digest", wraps=reader.file_digest) as files:
            first = reader.inventory_digest(".", "python")
            second = reader.inventory_digest(".", "python")
        self.assertEqual(first, second)
        self.assertEqual(files.call_count, 2)
        with mock.patch.object(admissions.time, "monotonic", return_value=reader.deadline):
            with self.assertRaises(ValueError):
                reader.inventory_digest(".", "python")
            with self.assertRaises(ValueError):
                reader.file_digest("app.py")
        self.put("new_caller.py", "value = 8\n")
        with self.assertRaises(ValueError):
            reader.recheck()


class OsDownloadDiagnosticAdmissionTests(unittest.TestCase):
    """Bind retained native evidence without granting changed-source reuse."""

    def setUp(self):
        self.root = Path(__file__).resolve().parents[1]
        self.evidence = json.loads((self.root / "profiles" /
            "opengrep-os-archive-recovery-review-20270102.json").read_bytes())
        catalogue = self.root / "profiles/opengrep-frozen-admissions.json"
        document = json.loads(catalogue.read_bytes())
        policy = json.loads((self.root / "profiles/security-scanners.json").read_bytes())
        self.consumer = admissions.load_catalogue(
            catalogue, policy["python_admissions"]["sha256"], expected=document["qualification"],
            repository="edithatogo/repository-standards", repository_id=1318044577, source=".")
        self.entry = next(entry for entry in self.consumer["findings"]
                          if entry["path"] == self.evidence["source"]["path"])

    def test_retained_native_observation_binds_exact_candidate_bytes(self):
        fingerprint = admissions.review.native_finding_sha256(self.evidence["native_finding"])
        self.assertEqual(fingerprint, self.evidence["native_finding_sha256"])
        for field, expected in (("finding_sha256", fingerprint),
                                ("source_sha256", self.evidence["source"]["source_sha256"])):
            with self.subTest(field=field):
                self.assertEqual(self.entry[field], expected)
        for field in ("path", "rule_id", "severity", "reason", "prerequisites",
                      "inventory_prerequisites"):
            self.assertEqual(self.entry[field], self.evidence["previous_entry"][field])


    def test_existing_callee_context_remains_exact(self):
        source = (self.root / self.entry["path"]).read_bytes()
        function = next(node for node in ast.parse(source).body
                        if isinstance(node, ast.FunctionDef) and node.name == "download")
        segment = ast.get_source_segment(source.decode(), function).encode()
        self.assertEqual(hashlib.sha256(segment).hexdigest(),
                         self.evidence["source"]["callee_source_sha256"])
        self.assertEqual(self.entry["prerequisites"], [])
        self.assertEqual(self.entry["inventory_prerequisites"], [])

    def test_previous_native_observation_remains_unchanged_history(self):
        retained = self.evidence["historical_review"]
        content = (self.root / retained["path"]).read_bytes()
        self.assertEqual(hashlib.sha256(content).hexdigest(), retained["sha256"])
        historical = json.loads(content)
        self.assertEqual(admissions.review.native_finding_sha256(historical["native_finding"]),
                         historical["native_finding_sha256"])
        self.assertEqual(self.evidence["previous_entry"]["finding_sha256"],
                         historical["native_finding_sha256"])
        self.assertEqual(self.evidence["previous_entry"]["source_sha256"],
                         historical["source"]["source_sha256"])
        self.assertNotEqual(self.entry["finding_sha256"], historical["native_finding_sha256"])

    def test_same_native_observation_cannot_admit_different_file_bytes(self):
        with tempfile.TemporaryDirectory(prefix="os-admission-context-") as directory:
            root = Path(directory)
            subprocess.run(["git", "init", "-q", str(root)], check=True, capture_output=True)
            path = root / self.entry["path"]
            path.parent.mkdir(parents=True)
            path.write_text("value = 1\n")
            subprocess.run(["git", "-C", str(root), "add", "--", self.entry["path"]],
                           check=True, capture_output=True)
            counts, receipt = admissions.match_admissions(
                root, dict(self.consumer, findings=[self.entry]),
                {"results": [self.evidence["native_finding"]]}, targets=[self.entry["path"]],
                run_process=opengrep.run_bounded, deadline=time.monotonic() + 10)
            self.assertEqual(counts, [0])
            self.assertEqual(receipt, {"applied_admissions": 0, "inactive_admissions": 1})


if __name__ == "__main__":
    unittest.main()
