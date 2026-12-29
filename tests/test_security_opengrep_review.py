"""Exact review evidence against inert native results and real temporary Git indexes."""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock

import security_opengrep as adapter
import security_opengrep_review as review


def make_declaration(root, native, expected, targets):
    return {
        "schema_version": 2, **copy.deepcopy(expected),
        "review_scope": ["WARNING", "ERROR"],
        "files": [{"path": path, "sha256": hashlib.sha256((root / path).read_bytes()).hexdigest()}
                  for path in targets],
        "finding_inventory_sha256": review.finding_inventory_sha256(native["results"]),
        "findings": [
            {"path": item["path"], "finding_sha256": review.native_finding_sha256(item),
             "reason": "PRIVATE_REASON_SENTINEL: this is an inert marker fixture.",
             "review_url": "https://github.com/example/inert/pull/1#issuecomment-1"}
            for item in native["results"] if item["extra"]["severity"] in review.REVIEW_SCOPE
        ],
    }


class ReviewEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="opengrep-review-test-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.git("init", "-q")
        (self.root / "first.py").write_text("marker = 1\n")
        (self.root / "second.py").write_text("marker = 2\n")
        self.git("add", ".")
        self.targets = ["first.py", "second.py"]
        self.expected = {
            "engine": {"name": "opengrep", "version": "1.33.1", "sha256": "a" * 64},
            "rules": {"manifest_sha256": "b" * 64, "effective_sha256": "c" * 64},
            "producer_config_sha256": "d" * 64, "source_path": ".",
            "inventory_sha256": adapter.inventory(self.root)["sha256"],
        }
        self.native = {
            "version": "1.33.1", "errors": [], "skipped_rules": [],
            "paths": {"scanned": list(self.targets), "skipped": []},
            "results": [
                {"check_id": "inert-marker-" + severity.lower(), "path": "first.py",
                 "start": {"line": 1, "col": 1}, "end": {"line": 1, "col": 11},
                 "extra": {"severity": severity, "message": "PRIVATE_NATIVE_SENTINEL",
                           "metadata": {"purpose": "inert-only"}, "lines": "marker = 1"}}
                for severity in ("WARNING", "ERROR", "INFO")
            ],
        }
        self.document = make_declaration(self.root, self.native, self.expected, self.targets)
        self.write()

    def git(self, *arguments):
        return subprocess.run(["git", *arguments], cwd=self.root, capture_output=True, check=True)

    def write(self, document=None, *, stage=True, raw=None):
        path = self.root / "review.json"
        path.write_text(raw if raw is not None else json.dumps(document or self.document), encoding="utf-8")
        if stage:
            self.git("add", "review.json")

    def validate(self, **arguments):
        options = {"native_report": self.native, "expected": self.expected,
                   "targets": self.targets, "run_process": adapter.run_bounded, "timeout": 30}
        options.update(arguments)
        return review.validate_reviewed_findings(self.root, "review.json", **options)

    def test_exact_scope_matches_without_suppressing_or_approving_any_finding(self):
        before = copy.deepcopy(self.native)
        receipt = self.validate()
        self.assertEqual(self.native, before)
        self.assertEqual(receipt["observed_findings"], 3)
        self.assertEqual(receipt["in_scope_findings"], 2)
        self.assertEqual(receipt["matched_declarations"], 2)
        self.assertEqual(receipt["undisposed_in_scope"], 0)
        self.assertEqual(receipt["undisposed_total"], 1)
        self.assertTrue(receipt["review_scope_complete"])
        self.assertFalse(receipt["all_findings_reviewed"])
        self.assertFalse(receipt["approval_verified"])
        self.assertEqual(receipt["gate_effect"], "none")
        encoded = json.dumps(receipt)
        for private in ("PRIVATE_", "first.py", "https://", self.document["findings"][0]["finding_sha256"],
                        self.document["finding_inventory_sha256"]):
            self.assertNotIn(private, encoded)
        self.assertEqual(receipt, self.validate())

    def test_native_identity_matches_legacy_canonicalization_including_unicode(self):
        finding = {"path": "inert.py", "extra": {"message": "ordinary caf\u00e9", "severity": "INFO"}}
        expected = hashlib.sha256(json.dumps(finding, sort_keys=True, separators=(",", ":"),
                                            ensure_ascii=False, allow_nan=False).encode()).hexdigest()
        self.assertEqual(review.native_finding_sha256(finding), expected)
        with self.assertRaises(ValueError):
            review.native_finding_sha256({"score": float("nan")})

    def test_engine_rules_configuration_scope_and_version_changes_fail(self):
        alternatives = [
            ("schema_version", 1), ("schema_version", True), ("source_path", "source"),
            ("inventory_sha256", "0" * 64), ("producer_config_sha256", "0" * 64),
            ("review_scope", ["ERROR"]), ("review_scope", ["WARNING", "ERROR", "INFO"]),
            ("engine", {**self.expected["engine"], "version": "different"}),
            ("engine", {**self.expected["engine"], "sha256": "0" * 64}),
            ("rules", {**self.expected["rules"], "manifest_sha256": "0" * 64}),
            ("rules", {**self.expected["rules"], "effective_sha256": "0" * 64}),
        ]
        for key, value in alternatives:
            with self.subTest(key=key, value=value):
                document = copy.deepcopy(self.document)
                document[key] = value
                self.write(document)
                with self.assertRaises(review.ReviewError):
                    self.validate()

    def test_changed_native_fields_fail_even_if_the_coordinate_and_inventory_are_rebound(self):
        native = copy.deepcopy(self.native)
        native["results"][0]["extra"]["message"] = "changed inert annotation"
        document = copy.deepcopy(self.document)
        document["finding_inventory_sha256"] = review.finding_inventory_sha256(native["results"])
        self.write(document)
        with self.assertRaises(review.ReviewError):
            self.validate(native_report=native)

    def test_new_removed_changed_and_duplicate_native_results_fail(self):
        for variant in ("new-warning", "removed-warning", "changed-info", "duplicate"):
            with self.subTest(variant=variant):
                native = copy.deepcopy(self.native)
                if variant == "new-warning":
                    item = copy.deepcopy(native["results"][0])
                    item["path"] = "second.py"
                    native["results"].append(item)
                elif variant == "removed-warning":
                    native["results"].pop(0)
                elif variant == "changed-info":
                    native["results"][2]["extra"]["metadata"]["purpose"] = "changed observation"
                else:
                    native["results"].append(copy.deepcopy(native["results"][0]))
                with self.assertRaises(review.ReviewError):
                    self.validate(native_report=native)

    def test_stale_missing_duplicate_or_info_dispositions_fail(self):
        for variant in ("stale", "missing", "duplicate", "info"):
            with self.subTest(variant=variant):
                document = copy.deepcopy(self.document)
                if variant == "stale":
                    document["findings"][0]["finding_sha256"] = "0" * 64
                elif variant == "missing":
                    document["findings"].pop()
                elif variant == "duplicate":
                    document["findings"].append(copy.deepcopy(document["findings"][0]))
                else:
                    item = copy.deepcopy(document["findings"][0])
                    item["finding_sha256"] = review.native_finding_sha256(self.native["results"][2])
                    document["findings"].append(item)
                self.write(document)
                with self.assertRaises(review.ReviewError):
                    self.validate()

    def test_source_census_and_hashes_must_be_exact(self):
        for variant in ("missing", "duplicate", "hash", "extra", "pattern", "parent", "order"):
            with self.subTest(variant=variant):
                document = copy.deepcopy(self.document)
                if variant == "missing":
                    document["files"].pop()
                elif variant == "duplicate":
                    document["files"][1] = copy.deepcopy(document["files"][0])
                elif variant == "hash":
                    document["files"][0]["sha256"] = "0" * 64
                elif variant == "extra":
                    document["files"].append({"path": "extra.py", "sha256": "0" * 64})
                elif variant == "pattern":
                    document["files"][0]["path"] = "*.py"
                elif variant == "parent":
                    document["files"][0]["path"] = "../first.py"
                else:
                    document["files"].reverse()
                self.write(document)
                with self.assertRaises(review.ReviewError):
                    self.validate()

    def test_worktree_and_index_edits_fail_separately(self):
        path = self.root / "first.py"
        path.write_text("marker = 3\n")
        with self.assertRaises(review.ReviewError):
            self.validate()
        self.git("add", "first.py")
        with self.assertRaises(review.ReviewError):
            self.validate()

    def test_untracked_unstaged_or_symlinked_declaration_is_not_admitted(self):
        self.git("rm", "--cached", "review.json")
        with self.assertRaises(review.ReviewError):
            self.validate()
        self.write()
        document = copy.deepcopy(self.document)
        document["findings"][0]["reason"] = "Unstaged altered reason"
        self.write(document, stage=False)
        with self.assertRaises(review.ReviewError):
            self.validate()
        (self.root / "review.json").unlink()
        (self.root / "review.json").symlink_to(self.root / "first.py")
        self.git("add", "review.json")
        with self.assertRaises(review.ReviewError):
            self.validate()

    def test_symlinked_source_and_unmerged_index_are_rejected(self):
        path = self.root / "first.py"
        path.unlink()
        path.symlink_to(self.root / "second.py")
        with self.assertRaises(review.ReviewError):
            self.validate()
        path.unlink()
        path.write_text("marker = 1\n")
        oid = self.git("rev-parse", ":first.py").stdout.strip().decode()
        self.git("update-index", "--force-remove", "first.py")
        subprocess.run(["git", "update-index", "--index-info"], cwd=self.root,
                       input=f"100644 {oid} 2\tfirst.py\n".encode(), check=True, capture_output=True)
        with self.assertRaises(review.ReviewError):
            self.validate()

    def test_duplicate_json_unknown_fields_invalid_review_reference_and_empty_reason_fail(self):
        alternatives = [
            json.dumps(self.document).replace('"schema_version": 2', '"schema_version": 2, "schema_version": 2'),
            json.dumps({**self.document, "approved": True}),
        ]
        for field, value in (("reason", " "), ("review_url", "https://example.invalid/approval"),
                             ("review_url", "https://github.com/example/inert/pull/1")):
            document = copy.deepcopy(self.document)
            document["findings"][0][field] = value
            alternatives.append(json.dumps(document))
        for raw in alternatives:
            with self.subTest(raw=raw[:50]):
                self.write(raw=raw)
                with self.assertRaises(review.ReviewError):
                    self.validate()

    def test_error_skip_missing_or_duplicate_native_coverage_fails(self):
        for variant in ("error", "rule-skip", "path-skip", "missing-skip-receipt", "missing", "duplicate", "version"):
            with self.subTest(variant=variant):
                native = copy.deepcopy(self.native)
                if variant == "error":
                    native["errors"] = [{"message": "PRIVATE_FAILURE_SENTINEL"}]
                elif variant == "rule-skip":
                    native["skipped_rules"] = ["inert-marker"]
                elif variant == "path-skip":
                    native["paths"]["skipped"] = ["first.py"]
                elif variant == "missing-skip-receipt":
                    native["paths"].pop("skipped")
                elif variant == "missing":
                    native["paths"]["scanned"].pop()
                elif variant == "duplicate":
                    native["paths"]["scanned"][1] = "first.py"
                else:
                    native["version"] = "different"
                with self.assertRaises(review.ReviewError):
                    self.validate(native_report=native)

    def test_index_object_size_is_bounded_before_reading_its_bytes(self):
        source_oid = self.git("rev-parse", ":first.py").stdout.strip().decode()
        commands = []

        def process(command, **kwargs):
            commands.append(command)
            if command[-3:] == ["cat-file", "-s", source_oid]:
                return subprocess.CompletedProcess(command, 0, stdout=b"999999999\n")
            return adapter.run_bounded(command, **kwargs)

        with self.assertRaises(review.ReviewError):
            self.validate(run_process=process)
        self.assertFalse(any(command[-3:] == ["cat-file", "blob", source_oid] for command in commands))

    def test_byte_budgets_and_shared_deadline_are_enforced(self):
        for name, limit in (("MAX_DECLARATION_BYTES", 8), ("MAX_FILE_BYTES", 8), ("MAX_SOURCE_BYTES", 16)):
            with self.subTest(name=name), mock.patch.object(review, name, limit), self.assertRaises(ValueError):
                self.validate()
        with self.assertRaises(review.ReviewError):
            self.validate(timeout=0)

    def test_clean_warning_error_scope_does_not_claim_info_is_reviewed(self):
        native = copy.deepcopy(self.native)
        native["results"] = [native["results"][2]]
        self.write(make_declaration(self.root, native, self.expected, self.targets))
        receipt = self.validate(native_report=native)
        self.assertEqual(receipt["matched_declarations"], 0)
        self.assertEqual(receipt["undisposed_total"], 1)
        self.assertFalse(receipt["all_findings_reviewed"])


if __name__ == "__main__":
    unittest.main()
