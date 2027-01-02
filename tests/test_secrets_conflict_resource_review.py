"""Exact source and native scanner controls for the conflict resource metadata."""

from __future__ import annotations

import ast
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import yaml

import secrets_scan as scanner


ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = os.environ.get("CONFLICT_RESOURCE_REVIEW_ROOT")
BINARY = os.environ.get("GITLEAKS_BINARY")
BASE = "44802870fdbf1a20bb63480c870ff7ee12c5be3e"
HEAD = "72245384f4ebb01ab1c3b586b3baf332133ae390"
TESTED = "cf7029bde4a2b8fd37670eab9066708be83358a6"
RECEIVED_BASE = "ca779132aaa13c706ee470397e0da12e96fc245e"
RECEIVED = "9dbde1a621b477c9a824820d1cf9095bac1db3da"
RECEIVED_TREE = "41ce85ce6547548c3c888cc94f956eab9acd41d8"
SOURCE = "scripts/conflict_coding_native.py"
BLOB = "bcb31306fcfb4a1d45e8f67f049bd5b767048172"
SOURCE_SHA256 = "a9ba052559ea4fffa4b5e30f9156632a25bcb2d7e7a3893edfd70947782c175a"
IDENTITY = (HEAD, SOURCE, "generic-api-key", 462,
            "d6f5a4b512a16d8bd82d0c550c386f3af69bc0930fa63cb642fa71586e96f0eb")
COPY = (IDENTITY, HEAD, BLOB, SOURCE_SHA256, 462)
RECEIVED_IDENTITY = (RECEIVED, *IDENTITY[1:])


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def counts(result):
    code, summary = result
    return (code, summary["detected_finding_count"],
            summary["reviewed_nonsecret_count"], summary["finding_count"])


class ConflictResourceRegistryTests(unittest.TestCase):
    def test_prior_ordered_records_and_limits_are_preserved(self):
        for path, key, length, digest, limit in (
            ("reviewed-findings.json", "findings", 1011,
             "e84462b421f18d64597df9dcbd7017105ae00fd840115f1fb917eaa0b08b59c3", 768 * 1024),
            ("reviewed-merge-copies.json", "copies", 569,
             "0eee1626fa791293dd8a7170b8f761f3286d9b71bfcaf694739be0381a62cec8", 560 * 1024),
        ):
            with self.subTest(path=path):
                raw = (ROOT / "privacy" / path).read_bytes()
                records = json.loads(raw)[key]
                self.assertEqual(hashlib.sha256(canonical(records[:length])).hexdigest(), digest)
                self.assertGreaterEqual(len(records), length + 1)
                self.assertLessEqual(len(raw), limit)
        self.assertEqual(scanner.MAX_REVIEW_REGISTRY_BYTES, 768 * 1024)
        self.assertEqual(scanner.MAX_MERGE_COPY_REGISTRY_BYTES, 560 * 1024)

    def test_only_exact_source_and_explicit_whole_file_copy_are_registered(self):
        reviewed = scanner.load_reviewed_findings()
        copies = scanner.load_reviewed_merge_copies(reviewed)
        self.assertTrue(IDENTITY in reviewed, "Exact source review is missing")
        self.assertTrue(COPY in copies, "Explicit whole-file copy review is missing")
        self.assertTrue(RECEIVED_IDENTITY in reviewed, "Actual receiving review is missing")
        self.assertNotIn((TESTED, *IDENTITY[1:]), reviewed)

    def test_existing_hosted_canary_requires_the_native_source_cases(self):
        workflow = yaml.load((ROOT / ".github/workflows/privacy-guard-tests.yml").read_text(),
                             Loader=yaml.BaseLoader)
        steps = {step["name"]: step for step in workflow["jobs"]["canary-scan"]["steps"] if "name" in step}
        fetch = steps["Fetch exact conflict resource review inputs"]
        verify = steps["Verify conflict resource source and copy boundaries"]
        retain = steps["Retain conflict resource privacy qualification"]
        self.assertEqual(workflow["permissions"], {"contents": "read"})
        for commit in (HEAD, TESTED, RECEIVED):
            self.assertIn(commit, fetch["run"])
        self.assertIn("core.hooksPath=/dev/null", fetch["run"])
        self.assertNotIn("--depth", fetch["run"])
        self.assertEqual(verify["env"]["CONFLICT_RESOURCE_REVIEW_ROOT"], "${{ github.workspace }}")
        self.assertIn("result.wasSuccessful() and not result.skipped and result.testsRun == 9", verify["run"])
        self.assertIn("len(observations) == 8", verify["run"])
        self.assertIn("'received_commit': review.RECEIVED", verify["run"])
        self.assertIn("'received_tree': review.RECEIVED_TREE", verify["run"])
        self.assertIn("source != os.environ['GITHUB_SHA']", verify["run"])
        self.assertEqual(retain["if"], "${{ always() }}")
        for step in (fetch, verify):
            self.assertNotIn("continue-on-error", step)
            self.assertEqual(subprocess.run(["bash", "-n"], input=step["run"], text=True,
                                            capture_output=True, timeout=5).returncode, 0)


@unittest.skipUnless(SOURCE_ROOT and BINARY, "Exact public source objects and native Gitleaks required")
class ConflictResourceNativeReviewTests(unittest.TestCase):
    observations = []

    @classmethod
    def setUpClass(cls):
        cls.observations = []
        cls.root = Path(SOURCE_ROOT).resolve()
        cls.binary = str(Path(BINARY).resolve())
        if hashlib.sha256(Path(cls.binary).read_bytes()).hexdigest() != (
            "88f91962aa2f93ac6ab281d553b9e125f5197bbbce38f9f2437f7299c32e5509"):
            raise AssertionError("Native scanner binary differs")
        cls.raw = scanner.git_bytes(cls.root, "show", HEAD + ":" + SOURCE)
        cls.reviewed = scanner.load_reviewed_findings()
        cls.copies = scanner.load_reviewed_merge_copies(cls.reviewed)
        tree = ast.parse(cls.raw)
        function = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                        and node.name == "resource_screen")
        keyword = next(node for node in ast.walk(function) if isinstance(node, ast.keyword)
                       and node.lineno == 462 and node.arg == "measurement_scope")
        # Reconstruct only an ordinary Python keyword prefix from its public AST.
        cls.value = keyword.arg + "="
        cls.finding = {"Commit": TESTED, "File": SOURCE, "RuleID": IDENTITY[2],
                       "StartLine": 462, "EndLine": 462, "Secret": cls.value,
                       "Match": cls.raw.decode().splitlines()[461]}

    def native(self, root, base, head, *, staged=False):
        result = scanner.scan(root, base=base, head=head, staged=staged, binary=self.binary)
        self.observations.append({"base": base, "head": head, "staged": staged,
                                  "counts": counts(result)})
        return counts(result)

    def git(self, root, *args, data=None):
        env = os.environ.copy()
        env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0",
                   GIT_AUTHOR_NAME="Authored fixture", GIT_AUTHOR_EMAIL="fixture@example.invalid",
                   GIT_COMMITTER_NAME="Authored fixture", GIT_COMMITTER_EMAIL="fixture@example.invalid")
        return subprocess.check_output(["git", "-C", str(root), "-c", "core.hooksPath=" + os.devnull,
                                        *args], input=data, env=env, stderr=subprocess.DEVNULL)

    def view(self, path):
        self.git(path, "init", "--quiet", "--shared=0600")
        common = Path(scanner.git_output(self.root, "rev-parse", "--git-common-dir"))
        if not common.is_absolute():
            common = self.root / common
        (path / ".git/objects/info/alternates").write_text(str(common.resolve() / "objects") + "\n")
        self.git(path, "update-ref", "refs/heads/main", BASE)
        self.git(path, "symbolic-ref", "HEAD", "refs/heads/main")
        self.git(path, "read-tree", BASE)
        self.git(path, "update-index", "--add", "--cacheinfo", "100644," + BLOB + "," + SOURCE)

    def test_exact_public_ast_and_complete_source_identity(self):
        self.assertEqual(hashlib.sha256(self.raw).hexdigest(), SOURCE_SHA256)
        self.assertEqual(scanner.git_output(self.root, "rev-parse", HEAD + ":" + SOURCE), BLOB)
        self.assertEqual(scanner.git_bytes(self.root, "show", TESTED + ":" + SOURCE), self.raw)
        self.assertEqual(hashlib.sha256(self.value.encode()).hexdigest(), IDENTITY[-1])
        self.assertEqual(scanner.git_output(self.root, "show", "-s", "--format=%P", TESTED), BASE + " " + HEAD)

    def test_original_range_requires_origin_and_copy_reviews(self):
        with patch.object(scanner, "load_reviewed_findings", return_value=self.reviewed - {IDENTITY}), \
                patch.object(scanner, "load_reviewed_merge_copies", return_value=self.copies - {COPY}):
            self.assertEqual(self.native(self.root, BASE, TESTED), (1, 2, 0, 2))
        # Synthetic 2-parent PR merge with byte-identical blob is admitted via reviewed-findings.json.
        with patch.object(scanner, "load_reviewed_merge_copies", return_value=self.copies - {COPY}):
            self.assertEqual(self.native(self.root, BASE, TESTED), (0, 2, 2, 0))
        self.assertEqual(self.native(self.root, BASE, TESTED), (0, 2, 2, 0))

    def test_actual_receiving_squash_requires_its_own_exact_review(self):
        self.assertEqual(scanner.git_output(self.root, "show", "-s", "--format=%P", RECEIVED),
                         RECEIVED_BASE)
        self.assertEqual(scanner.git_output(self.root, "rev-parse", RECEIVED + "^{tree}"),
                         RECEIVED_TREE)
        self.assertEqual(scanner.git_bytes(self.root, "show", RECEIVED + ":" + SOURCE), self.raw)
        self.assertEqual(scanner.git_output(self.root, "rev-parse", RECEIVED + ":" + SOURCE), BLOB)
        self.assertFalse(scanner.is_reviewed_merge_copy(
            self.finding | {"Commit": RECEIVED}, self.copies, self.root, enabled=True))
        with patch.object(scanner, "load_reviewed_findings",
                          return_value=self.reviewed - {RECEIVED_IDENTITY}):
            self.assertEqual(self.native(self.root, RECEIVED_BASE, RECEIVED), (1, 1, 0, 1))
        self.assertEqual(self.native(self.root, RECEIVED_BASE, RECEIVED), (0, 1, 1, 0))

    def test_copy_requires_every_coordinate_and_complete_blob(self):
        self.assertTrue(scanner.is_reviewed_merge_copy(self.finding, self.copies, self.root, enabled=True))
        self.assertFalse(scanner.is_reviewed_merge_copy(self.finding, self.copies, self.root, enabled=False))
        for change in ({"Commit": HEAD}, {"File": "unreviewed.py"}, {"RuleID": "another-rule"},
                       {"StartLine": 463}, {"EndLine": 463}, {"Secret": "unreviewed neighboring value"}):
            with self.subTest(field=next(iter(change))):
                self.assertFalse(scanner.is_reviewed_merge_copy(self.finding | change, self.copies,
                                                                self.root, enabled=True))
        for copy in ((IDENTITY, HEAD, "0" * 40, SOURCE_SHA256, 462),
                     (IDENTITY, HEAD, BLOB, "0" * 64, 462)):
            self.assertFalse(scanner.is_reviewed_merge_copy(self.finding, {copy}, self.root, enabled=True))

    def test_staged_source_and_unreviewed_neighbor_still_block(self):
        with tempfile.TemporaryDirectory(prefix="conflict-resource-staged-") as directory:
            root = Path(directory)
            self.view(root)
            self.assertEqual(self.native(root, None, "HEAD", staged=True), (1, 1, 0, 1))
            invented = "".join(str(index % 10) + chr(65 + (index * 7) % 26) for index in range(24))
            neighbor = ("api_key = '" + invented + "'\n").encode()
            blob = self.git(root, "hash-object", "-w", "--stdin", data=neighbor).decode().strip()
            self.git(root, "update-index", "--add", "--cacheinfo", "100644," + blob + ",unreviewed.txt")
            self.assertEqual(self.native(root, None, "HEAD", staged=True), (1, 2, 0, 2))

    def test_changed_complete_file_in_two_parent_merge_still_blocks(self):
        with tempfile.TemporaryDirectory(prefix="conflict-resource-changed-") as directory:
            root = Path(directory)
            self.view(root)
            changed = self.raw + b"\n# Authored whole-file identity negative.\n"
            blob = self.git(root, "hash-object", "-w", "--stdin", data=changed).decode().strip()
            self.git(root, "update-index", "--add", "--cacheinfo", "100644," + blob + "," + SOURCE)
            tree = self.git(root, "write-tree").decode().strip()
            commit = self.git(root, "commit-tree", tree, "-p", BASE, "-p", HEAD,
                              data=b"Authored source-copy negative\n").decode().strip()
            self.assertEqual(self.native(root, BASE, commit), (1, 2, 1, 1))


if __name__ == "__main__":
    unittest.main()
