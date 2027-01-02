"""Exact source and native controls for retained maintenance receipt checksums."""

from __future__ import annotations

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
SOURCE_ROOT = os.environ.get("MAINTENANCE_HISTORY_REVIEW_ROOT")
BINARY = os.environ.get("GITLEAKS_BINARY")
BASE = "c51867feab3673ab2a06bc753615661790ae3f77"
HEAD = "f2568e8ce55eb9b01260d7a8183e09235b2efc74"
TESTED = "b058f7c0c555efa6cb9add89a0cdb8eeabfd377d"
PR_HEAD = "29a258d70b7702e3e76416eb96b88c54019bf309"
SOURCE = "conductor/tracks/mini_swe_agent_consolidation_20261231/rollout-followthrough-evidence-20270102.json"
BLOB = "91524b203a2ab42ed937ecd95b005a81bcae8c3c"
SOURCE_SHA256 = "90eafd70edef58ca088035e8a61a4fd29c0f0d680f4e68736cf7952c81e83d89"
WORKFLOW = ".github/workflows/agent-secret-leak-detector.yml"
WORKFLOW_BLOB = "32c5afbb38ee2e8e7154d1b565948c0b732f9808"
VALUE_SHA256 = "22e1cfa1e62859145cc0cf5ea64140e749b21f928a77350fad6a5d2d3303f3d9"
IDENTITIES = {(commit, SOURCE, "generic-api-key", 37, VALUE_SHA256)
              for commit in (HEAD, TESTED)}


class MaintenanceHistoryRegistryTests(unittest.TestCase):
    def test_original_prefix_and_limits_are_preserved(self):
        raw = (ROOT / "privacy/reviewed-findings.json").read_bytes()
        self.assertEqual(hashlib.sha256(raw[:768468]).hexdigest(),
                         "72b2408c361bbb4127ba1d3d908c97afb546c43c285862a10a909c5138effb7d")
        preceding = json.loads(raw)["findings"][:1033]
        canonical = json.dumps(preceding, sort_keys=True, separators=(",", ":")).encode()
        self.assertEqual(hashlib.sha256(canonical).hexdigest(),
                         "19e1f2c8ea6a15278804e8bf6a419579f7013ecbaa7701893ae64b71e8d05981")
        self.assertLessEqual(len(raw), scanner.MAX_REVIEW_REGISTRY_BYTES)
        self.assertEqual(scanner.MAX_REVIEW_REGISTRY_BYTES, 768 * 1024)
        self.assertEqual(scanner.MAX_MERGE_COPY_REGISTRY_BYTES, 560 * 1024)

    def test_only_the_two_observed_identities_are_appended(self):
        reviewed = scanner.load_reviewed_findings()
        self.assertEqual({identity for identity in reviewed if identity[1] == SOURCE}, IDENTITIES)
        copies = scanner.load_reviewed_merge_copies(reviewed)
        self.assertFalse(any(copy[0][1] == SOURCE for copy in copies))

    def test_existing_canary_requires_native_source_controls(self):
        workflow = yaml.load((ROOT / ".github/workflows/privacy-guard-tests.yml").read_text(),
                             Loader=yaml.BaseLoader)
        steps = {step["name"]: step for step in workflow["jobs"]["canary-scan"]["steps"]
                 if "name" in step}
        names = ("Fetch exact maintenance history review inputs",
                 "Verify maintenance history checksum boundaries",
                 "Retain maintenance history privacy qualification")
        for name in names:
            self.assertTrue(name in steps, "Missing native maintenance history canary step")
        fetch, verify, retain = (steps[name] for name in names)
        self.assertEqual(workflow["permissions"], {"contents": "read"})
        for commit in (BASE, HEAD, TESTED):
            self.assertIn(commit, fetch["run"])
        self.assertIn("core.hooksPath=/dev/null", fetch["run"])
        self.assertNotIn("--depth", fetch["run"])
        self.assertEqual(verify["env"]["MAINTENANCE_HISTORY_REVIEW_ROOT"], "${{ github.workspace }}")
        self.assertIn("result.wasSuccessful() and not result.skipped and result.testsRun == 7", verify["run"])
        self.assertIn("len(observations) == 9", verify["run"])
        self.assertIn("source != os.environ['GITHUB_SHA']", verify["run"])
        self.assertEqual(retain["if"], "${{ always() }}")
        for step in (fetch, verify):
            self.assertNotIn("continue-on-error", step)
            self.assertEqual(subprocess.run(["bash", "-n"], input=step["run"], text=True,
                                            capture_output=True, timeout=5).returncode, 0)


@unittest.skipUnless(SOURCE_ROOT and BINARY, "Exact public source objects and native Gitleaks required")
class MaintenanceHistoryNativeReviewTests(unittest.TestCase):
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

    def native(self, root, base, head, *, staged=False, control):
        code, summary = scanner.scan(root, base=base, head=head, staged=staged, binary=self.binary)
        counts = (code, summary["detected_finding_count"],
                  summary["reviewed_nonsecret_count"], summary["finding_count"])
        self.observations.append({"control": control, "base": base, "head": head,
                                  "staged": staged, "counts": counts})
        return counts

    def git(self, root, *args, data=None):
        env = scanner.clean_environment()
        env.update(GIT_AUTHOR_NAME="Authored fixture", GIT_AUTHOR_EMAIL="fixture@example.invalid",
                   GIT_COMMITTER_NAME="Authored fixture", GIT_COMMITTER_EMAIL="fixture@example.invalid")
        return subprocess.check_output(["git", "-C", str(root), *args], input=data, env=env,
                                       stderr=subprocess.DEVNULL)

    def view(self, path, revision):
        self.git(path, "init", "--quiet", "--shared=0600")
        common = Path(scanner.git_output(self.root, "rev-parse", "--git-common-dir"))
        if not common.is_absolute():
            common = self.root / common
        (path / ".git/objects/info/alternates").write_text(str(common.resolve() / "objects") + "\n")
        # Preserve an existing shallow boundary; this fixture never claims a full audit.
        if (common / "shallow").exists():
            (path / ".git/shallow").write_bytes((common / "shallow").read_bytes())
        self.git(path, "update-ref", "refs/heads/main", revision)
        self.git(path, "symbolic-ref", "HEAD", "refs/heads/main")
        self.git(path, "read-tree", revision)

    def test_actual_public_checksum_and_source_role(self):
        self.assertEqual(hashlib.sha256(self.raw).hexdigest(), SOURCE_SHA256)
        value = json.loads(self.raw)["source_sha256"][WORKFLOW]
        self.assertEqual(hashlib.sha256(value.encode()).hexdigest(), VALUE_SHA256)
        line = self.raw.decode().splitlines()[36].strip().rstrip(",")
        self.assertEqual(json.loads("{" + line + "}"), {WORKFLOW: value})
        for commit in (HEAD, TESTED):
            with self.subTest(commit=commit):
                self.assertEqual(scanner.git_bytes(self.root, "show", commit + ":" + SOURCE), self.raw)
                self.assertEqual(scanner.git_output(self.root, "rev-parse", commit + ":" + SOURCE), BLOB)
                workflow = scanner.git_bytes(self.root, "show", commit + ":" + WORKFLOW)
                self.assertEqual(len(workflow), 13289)
                self.assertEqual(hashlib.sha256(workflow).hexdigest(), value)
                entry = scanner.git_output(self.root, "ls-tree", commit, "--", WORKFLOW)
                self.assertEqual(entry, "100644 blob " + WORKFLOW_BLOB + "\t" + WORKFLOW)
        self.assertEqual(scanner.git_output(self.root, "show", "-s", "--format=%P", TESTED),
                         BASE + " " + PR_HEAD)

    def test_actual_range_requires_exact_reviews_and_preserves_failure(self):
        with patch.object(scanner, "load_reviewed_findings", return_value=self.reviewed - IDENTITIES):
            self.assertEqual(self.native(self.root, BASE, TESTED, control="without_new_reviews"),
                             (1, 2, 0, 2))
        self.assertEqual(self.native(self.root, BASE, TESTED, control="candidate_exact_reviews"),
                         (0, 2, 2, 0))

    def test_each_identity_coordinate_mismatch_remains_blocking(self):
        for index, replacement in enumerate(("f" * 40, "unreviewed.json", "another-rule", 38, "0" * 64)):
            with self.subTest(coordinate=index):
                changed = {identity[:index] + (replacement,) + identity[index + 1:]
                           for identity in IDENTITIES}
                with patch.object(scanner, "load_reviewed_findings",
                                  return_value=(self.reviewed - IDENTITIES) | changed):
                    self.assertEqual(self.native(self.root, BASE, TESTED,
                                                 control="mismatched_coordinate_" + str(index)),
                                     (1, 2, 0, 2))

    def test_staged_source_and_committed_neighbor_still_block(self):
        with tempfile.TemporaryDirectory(prefix="maintenance-history-staged-") as directory:
            root = Path(directory)
            self.view(root, BASE)
            self.git(root, "update-index", "--add", "--cacheinfo", "100644," + BLOB + "," + SOURCE)
            self.assertEqual(self.native(root, None, "HEAD", staged=True, control="staged_source"),
                             (1, 1, 0, 1))
        with tempfile.TemporaryDirectory(prefix="maintenance-history-neighbor-") as directory:
            root = Path(directory)
            self.view(root, TESTED)
            invented = hashlib.sha256(b"maintenance-history-negative-control").hexdigest()
            neighbor = ("api_key = '" + invented + "'\n").encode()
            blob = self.git(root, "hash-object", "-w", "--stdin", data=neighbor).decode().strip()
            self.git(root, "update-index", "--add", "--cacheinfo", "100644," + blob + ",unreviewed.txt")
            tree = self.git(root, "write-tree").decode().strip()
            commit = self.git(root, "commit-tree", tree, "-p", TESTED,
                              data=b"Authored neighboring detection control\n").decode().strip()
            self.assertEqual(self.native(root, BASE, commit, control="unreviewed_neighbor"),
                             (1, 3, 2, 1))


if __name__ == "__main__":
    unittest.main()
