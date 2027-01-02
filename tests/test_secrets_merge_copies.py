"""Exact whole-file provenance for explicitly reviewed copies in real merges."""

from __future__ import annotations

import hashlib
import json
import unittest
from unittest.mock import patch

import secrets_scan as scanner
from test_secrets_scan import GITLEAKS_BINARY, RepositoryCase


class MergeCopyTests(RepositoryCase):
    def setUp(self) -> None:
        super().setUp()
        # A checksum of invented source bytes; no production match is a fixture.
        self.value = hashlib.sha256(b"Invented immutable source bytes.\n").hexdigest()
        self.path = "receipt.txt"
        self.match = "api_key = " + self.value
        (self.root / self.path).write_text(self.match + "\n")
        self.git("add", self.path)
        self.git("commit", "--quiet", "-m", "Invented reviewed source checksum")
        self.origin = self.git("rev-parse", "HEAD")
        # An unrelated inserted line shifts the same original match. The entire
        # resulting file is separately bound; a value-only copy is insufficient.
        (self.root / self.path).write_text("Reviewed source checksum.\n" + self.match + "\n")
        self.git("add", self.path)
        self.git("commit", "--quiet", "-m", "Retained source with new context")
        self.anchor = self.git("rev-parse", "HEAD")
        self.raw = (self.root / self.path).read_bytes()
        self.blob = self.git("rev-parse", self.anchor + ":" + self.path)
        self.original = {
            "commit": self.origin, "path": self.path, "rule_id": "generic-api-key",
            "line": 1, "value_sha256": hashlib.sha256(self.value.encode()).hexdigest(),
        }
        self.entry = {
            "origin": self.original, "source_commit": self.anchor,
            "source_blob": self.blob, "source_sha256": hashlib.sha256(self.raw).hexdigest(),
            "source_line": 2,
            "reason": "The exact invented checksum and complete source file were independently reviewed.",
            "evidence_urls": ["https://github.com/example/project/commit/" + self.anchor],
        }
        self.reviewed = {tuple(self.original.values())}
        self.registry = self.directory / "original-reviews.json"
        self.registry.write_text(json.dumps({"schema_version": 1, "findings": [
            self.original | {"reason": self.entry["reason"],
                             "evidence_urls": self.entry["evidence_urls"]}
        ]}))
        self.enterContext(patch.object(scanner, "TRUSTED_REVIEWED_FINDINGS", self.registry))
        self.write_copies([self.entry])
        self.git("checkout", "--quiet", "-b", "receiver", self.base)
        (self.root / "README.md").write_text("Independent receiving edit.\n")
        self.git("add", "README.md")
        self.git("commit", "--quiet", "-m", "Receiving branch")
        self.git("merge", "--quiet", "--no-ff", "--no-edit", self.anchor)
        self.merge = self.git("rev-parse", "HEAD")
        self.finding = {
            "Commit": self.merge, "File": self.path, "RuleID": "generic-api-key",
            "StartLine": 2, "EndLine": 2, "Secret": self.value, "Match": self.match,
        }

    def write_copies(self, entries) -> None:
        self.merge_registry.write_text(json.dumps({"schema_version": 1, "copies": entries}))

    def admit(self, finding=None, copies=None, enabled=True) -> bool:
        return scanner.is_reviewed_merge_copy(
            self.finding if finding is None else finding,
            scanner.load_reviewed_merge_copies(self.reviewed) if copies is None else copies,
            self.root, enabled=enabled,
        )

    def test_exact_source_blob_and_ancestry_admit_the_merge_copy(self) -> None:
        self.assertTrue(self.admit())
        self.assertFalse(scanner.is_reviewed_nonsecret(self.finding, self.reviewed, enabled=True))

    def test_every_finding_coordinate_and_actual_preimage_must_agree(self) -> None:
        for field, value in (("Commit", "f" * 40), ("File", "other.txt"),
                             ("RuleID", "github-pat"), ("StartLine", 1),
                             ("Secret", "different invented value"), ("EndLine", 3),
                             ("Match", self.match + "changed")):
            with self.subTest(field=field):
                self.assertFalse(self.admit(self.finding | {field: value}))
        self.assertFalse(self.admit(enabled=False))
        self.assertFalse(self.admit(copies=set()))

    def test_nonmerge_and_missing_ancestry_do_not_admit(self) -> None:
        self.assertFalse(self.admit(self.finding | {"Commit": self.anchor}))
        self.assertFalse(self.admit(self.finding | {"Commit": self.origin}))
        actual_git = scanner.git_output

        def unavailable_ancestry(root, *args, **kwargs):
            if args[0] == "merge-base":
                raise scanner.ScanError("git_validation_failed")
            return actual_git(root, *args, **kwargs)

        with patch.object(scanner, "git_output", unavailable_ancestry):
            self.assertFalse(self.admit())

    def test_source_revision_blob_checksum_and_line_are_all_pinned(self) -> None:
        for field, value in (("source_commit", self.base), ("source_blob", "f" * 40),
                             ("source_sha256", "0" * 64), ("source_line", 1)):
            with self.subTest(field=field):
                self.write_copies([self.entry | {field: value}])
                self.assertFalse(self.admit())

    def test_a_changed_complete_file_in_a_merge_still_blocks(self) -> None:
        self.git("checkout", "--quiet", "-b", "changed-source", self.anchor)
        (self.root / self.path).write_bytes(self.raw + b"Another line.\n")
        self.git("add", self.path)
        self.git("commit", "--quiet", "-m", "Changed complete source")
        changed = self.git("rev-parse", "HEAD")
        self.git("checkout", "--quiet", "-b", "changed-receiver", self.base)
        self.git("merge", "--quiet", "--no-ff", "--no-edit", changed)
        self.assertFalse(self.admit(self.finding | {"Commit": self.git("rev-parse", "HEAD")}))

    def test_later_merge_requires_the_same_complete_reviewed_blob(self) -> None:
        self.git("checkout", "--quiet", "-b", "later-receiver", self.base)
        (self.root / "new.txt").write_text("Independent later receiving edit.\n")
        self.git("add", "new.txt")
        self.git("commit", "--quiet", "-m", "Later receiving branch")
        self.git("merge", "--quiet", "--no-ff", "--no-edit", self.anchor)
        later = self.git("rev-parse", "HEAD")
        self.assertNotEqual(later, self.merge)
        self.assertTrue(self.admit(self.finding | {"Commit": later}))

    def test_identical_blob_on_an_unrelated_lineage_is_not_a_reviewed_copy(self) -> None:
        self.git("checkout", "--quiet", "-b", "independent-source", self.base)
        (self.root / self.path).write_bytes(self.raw)
        self.git("add", self.path)
        self.git("commit", "--quiet", "-m", "Independent identical synthetic bytes")
        independent = self.git("rev-parse", "HEAD")
        self.git("checkout", "--quiet", "-b", "independent-receiver", self.base)
        self.git("merge", "--quiet", "--no-ff", "--no-edit", independent)
        finding = self.finding | {"Commit": self.git("rev-parse", "HEAD")}
        self.assertFalse(self.admit(finding))
        self.write_copies([self.entry | {"source_commit": independent}])
        self.assertFalse(self.admit(finding))

    def test_changed_file_mode_does_not_preserve_the_reviewed_artifact(self) -> None:
        self.git("checkout", "--quiet", "-b", "mode-source", self.anchor)
        (self.root / self.path).chmod(0o755)
        self.git("add", self.path)
        self.git("commit", "--quiet", "-m", "Changed synthetic source mode")
        changed = self.git("rev-parse", "HEAD")
        self.git("checkout", "--quiet", "-b", "mode-receiver", self.base)
        self.git("merge", "--quiet", "--no-ff", "--no-edit", changed)
        self.assertFalse(self.admit(self.finding | {"Commit": self.git("rev-parse", "HEAD")}))

    def test_shallow_history_unavailable_objects_and_oversized_preimage_block(self) -> None:
        actual_git = scanner.git_output
        for command, value in (("rev-parse", "true"), ("cat-file", str(scanner.MAX_MERGE_SOURCE_BYTES + 1))):
            def substituted(root, *args, **kwargs):
                return value if args[0] == command else actual_git(root, *args, **kwargs)

            with self.subTest(command=command), patch.object(scanner, "git_output", substituted):
                self.assertFalse(self.admit())
        with patch.object(scanner, "git_bytes", side_effect=scanner.ScanError("git_unavailable")):
            self.assertFalse(self.admit())

    def test_staged_and_unreviewed_neighbor_findings_remain_blocking(self) -> None:
        code, summary = self.scan(staged=True, binary=self.fake_binary([self.finding], 1))
        self.assertEqual((code, summary["reviewed_nonsecret_count"], summary["finding_count"]), (1, 0, 1))
        neighbor = self.finding | {"Secret": "A separate invented unreviewed value"}
        code, summary = self.scan(binary=self.fake_binary([self.finding, neighbor], 1))
        self.assertEqual((code, summary["detected_finding_count"], summary["reviewed_nonsecret_count"],
                          summary["finding_count"]), (1, 2, 1, 1))
        self.assertNotIn(self.value, json.dumps(summary))
        self.assertNotIn(neighbor["Secret"], json.dumps(summary))

    def test_registry_missing_unknown_duplicate_or_unreviewed_records_fail_closed(self) -> None:
        malformed = []
        for field, value in (("source_commit", "HEAD"), ("source_blob", "0" * 40),
                             ("source_sha256", "bad"), ("source_line", True),
                             ("reason", "short"), ("evidence_urls", ["file:///tmp/proof"])):
            malformed.append([self.entry | {field: value}])
        malformed.extend(([self.entry, self.entry], [self.entry | {"extra": True}],
                          [self.entry | {"origin": self.original | {"commit": "f" * 40}}]))
        for entries in malformed:
            with self.subTest(fields=list(entries[0])):
                self.write_copies(entries)
                with self.assertRaisesRegex(scanner.ScanError, "^invalid_reviewed_merge_copies$"):
                    scanner.load_reviewed_merge_copies(self.reviewed)
        self.merge_registry.unlink()
        with self.assertRaisesRegex(scanner.ScanError, "^reviewed_merge_copies_unavailable$"):
            scanner.load_reviewed_merge_copies(self.reviewed)

    def test_registry_limit_accepts_exactly_the_limit_and_refuses_one_byte_more(self) -> None:
        raw = self.merge_registry.read_bytes()
        self.merge_registry.write_bytes(raw + b" " * (scanner.MAX_MERGE_COPY_REGISTRY_BYTES - len(raw)))
        self.assertEqual(len(scanner.load_reviewed_merge_copies(self.reviewed)), 1)
        with self.merge_registry.open("ab") as stream:
            stream.write(b" ")
        with self.assertRaisesRegex(scanner.ScanError, "^invalid_reviewed_merge_copies$"):
            scanner.load_reviewed_merge_copies(self.reviewed)

    @unittest.skipUnless(GITLEAKS_BINARY, "Verified Gitleaks binary required; set GITLEAKS_BINARY")
    def test_real_gitleaks_detects_exact_and_merge_copies_then_blocks_neighbor(self) -> None:
        code, summary = self.scan(full_history=True, binary=GITLEAKS_BINARY)
        self.assertEqual((code, summary["detected_finding_count"], summary["reviewed_nonsecret_count"],
                          summary["finding_count"]), (0, 2, 2, 0))
        self.write_copies([])
        code, summary = self.scan(full_history=True, binary=GITLEAKS_BINARY)
        self.assertEqual((code, summary["reviewed_nonsecret_count"], summary["finding_count"]), (1, 1, 1))
        self.write_copies([self.entry])
        neighbor = hashlib.sha256(b"Invented unreviewed neighboring input.").hexdigest()
        (self.root / "neighbor.txt").write_text("api_key = " + neighbor + "\n")
        self.git("add", "neighbor.txt")
        self.git("commit", "--quiet", "-m", "Additional unreviewed synthetic finding")
        code, summary = self.scan(full_history=True, binary=GITLEAKS_BINARY)
        self.assertEqual((code, summary["detected_finding_count"], summary["reviewed_nonsecret_count"],
                          summary["finding_count"]), (1, 3, 2, 1))
        self.assertNotIn(self.value, json.dumps(summary))
        self.assertNotIn(neighbor, json.dumps(summary))



class SyntheticPullRequestMergeTests(RepositoryCase):
    def setUp(self) -> None:
        super().setUp()
        self.value = hashlib.sha256(b"Invented synthetic PR merge fixture.\n").hexdigest()
        self.path = "receipt.txt"
        self.match = "api_key = " + self.value
        (self.root / self.path).write_text(self.match + "\n")
        self.git("add", self.path)
        self.git("commit", "--quiet", "-m", "Add reviewed fixture")
        self.origin = self.git("rev-parse", "HEAD")
        self.entry = {
            "commit": self.origin,
            "path": self.path,
            "rule_id": "generic-api-key",
            "line": 1,
            "value_sha256": hashlib.sha256(self.value.encode()).hexdigest(),
        }
        self.reviewed = {tuple(self.entry.values())}
        self.registry = self.directory / "synthetic-reviews.json"
        self.registry.write_text(json.dumps({
            "schema_version": 1,
            "findings": [
                self.entry | {
                    "reason": "The exact invented checksum was independently reviewed.",
                    "evidence_urls": ["https://github.com/example/project/commit/" + self.origin],
                }
            ],
        }))
        self.enterContext(patch.object(scanner, "TRUSTED_REVIEWED_FINDINGS", self.registry))
        self.merge_registry.write_text(json.dumps({"schema_version": 1, "copies": []}))

        self.git("checkout", "--quiet", "-b", "receiver", self.base)
        (self.root / "README.md").write_text("Independent base commit.\n")
        self.git("add", "README.md")
        self.git("commit", "--quiet", "-m", "Base branch update")
        self.receiver_tip = self.git("rev-parse", "HEAD")

        # Create a 2-parent merge commit with GitHub's exact synthetic PR merge message.
        self.git(
            "merge", "--quiet", "--no-ff",
            "-m", f"Merge {self.origin} into {self.receiver_tip}",
            self.origin,
        )
        self.synthetic_merge = self.git("rev-parse", "HEAD")
        self.finding = {
            "Commit": self.synthetic_merge,
            "File": self.path,
            "RuleID": "generic-api-key",
            "StartLine": 1,
            "EndLine": 1,
            "Secret": self.value,
            "Match": self.match,
        }

    def admit(self, finding=None, reviewed=None, enabled=True) -> bool:
        return scanner.is_reviewed_synthetic_merge_finding(
            self.finding if finding is None else finding,
            self.reviewed if reviewed is None else reviewed,
            self.root,
            enabled=enabled,
        )

    def test_synthetic_pr_merge_matches_verified_ancestor_entry(self) -> None:
        self.assertTrue(self.admit())
        self.assertFalse(scanner.is_reviewed_nonsecret(self.finding, self.reviewed, enabled=True))
        code, summary = self.scan(binary=self.fake_binary([self.finding], 1))
        self.assertEqual((code, summary["status"], summary["reviewed_nonsecret_count"],
                          summary["finding_count"]), (0, "reviewed_nonsecret", 1, 0))

    def test_mismatching_coordinates_or_disabled_or_staged_are_rejected(self) -> None:
        for field, value in (
            ("Commit", "f" * 40),
            ("File", "other.txt"),
            ("RuleID", "github-pat"),
            ("StartLine", 2),
            ("EndLine", 2),
            ("Secret", "different invented value"),
            ("Match", self.match + "extra"),
        ):
            with self.subTest(field=field):
                self.assertFalse(self.admit(self.finding | {field: value}))
        self.assertFalse(self.admit(enabled=False))
        self.assertFalse(self.admit(reviewed=set()))
        code, summary = self.scan(staged=True, binary=self.fake_binary([self.finding], 1))
        self.assertEqual((code, summary["reviewed_nonsecret_count"], summary["finding_count"]), (1, 0, 1))

    def test_non_synthetic_message_single_parent_and_non_ancestor_are_rejected(self) -> None:
        # Single-parent commit
        self.assertFalse(self.admit(self.finding | {"Commit": self.origin}))

        # Regular (non-synthetic) 2-parent merge commit message
        self.git("checkout", "--quiet", "-b", "regular-merge", self.receiver_tip)
        self.git("merge", "--quiet", "--no-ff", "--no-edit", self.origin)
        regular_merge = self.git("rev-parse", "HEAD")
        self.assertFalse(self.admit(self.finding | {"Commit": regular_merge}))

        # Unrelated non-ancestor branch with identical file bytes & synthetic message
        self.git("checkout", "--quiet", "-b", "unrelated-head", self.base)
        (self.root / self.path).write_text(self.match + "\n")
        self.git("add", self.path)
        self.git("commit", "--quiet", "-m", "Unrelated identical bytes")
        unrelated_head = self.git("rev-parse", "HEAD")
        self.git("checkout", "--quiet", "-b", "unrelated-base", self.base)
        (self.root / "other.txt").write_text("Other base edit.\n")
        self.git("add", "other.txt")
        self.git("commit", "--quiet", "-m", "Unrelated base")
        unrelated_base = self.git("rev-parse", "HEAD")
        self.git(
            "merge", "--quiet", "--no-ff",
            "-m", f"Merge {unrelated_head} into {unrelated_base}",
            unrelated_head,
        )
        unrelated_merge = self.git("rev-parse", "HEAD")
        self.assertFalse(self.admit(self.finding | {"Commit": unrelated_merge}))

    def test_modified_blob_in_synthetic_merge_is_rejected(self) -> None:
        self.git("checkout", "--quiet", "-b", "modified-head", self.origin)
        (self.root / self.path).write_text(self.match + "\nExtra unreviewed line.\n")
        self.git("add", self.path)
        self.git("commit", "--quiet", "-m", "Modify reviewed file")
        modified_head = self.git("rev-parse", "HEAD")
        self.git("checkout", "--quiet", "-b", "modified-base", self.receiver_tip)
        self.git(
            "merge", "--quiet", "--no-ff",
            "-m", f"Merge {modified_head} into {self.receiver_tip}",
            modified_head,
        )
        modified_merge = self.git("rev-parse", "HEAD")
        self.assertFalse(self.admit(self.finding | {"Commit": modified_merge}))

if __name__ == "__main__":
    unittest.main()
