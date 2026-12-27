"""Exact Align source-digest review with native, unchanged scanner controls."""

from __future__ import annotations

from contextlib import redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import unittest
from unittest.mock import patch

import secrets_scan as scanner
from test_secrets_scan import EXPECTED_REVIEW_REGISTRY_BYTES, GITLEAKS_BINARY, RepositoryCase


CONSUMER_REVISION = "dc04b89d04131cb5461fa61f07f8e0717e49b262"
PRODUCER_REVISION = "1fea75cea56f0a71a789c62422e32418aff5bcdb"
PRODUCER_BLOB = "a313cc454b302b9f0852711c2860cc34505b890e"
VALUE_DIGEST = "27efb40713fe58b0c649d561f4324718dedf0f60a4c6e8e607bff4f6a7f35f7b"
RULE = "generic-api-key"
KNOWN = (
    ("conductor/standards-lock.json", 30, "9e11dca72e152aeb888d2bd3bb119f0cc2c37eb8"),
    ("scripts/verify.py", 37, "ee24b57d4e9a8ab61bebe051338567505d681c4d"),
)
PRIOR_RECORDS_DIGEST = "60ec95e79127c652ff65aa65b628452f04e14bedc39bc3d3e45e502ee6b3a1cb"


def git_blob_identity(raw: bytes) -> str:
    header = b"blob " + str(len(raw)).encode("ascii") + bytes([0])
    return hashlib.sha1(header + raw, usedforsecurity=False).hexdigest()


def expected_observations():
    return {(CONSUMER_REVISION, path, RULE, line, VALUE_DIGEST, blob)
            for path, line, blob in KNOWN}


def emit_verified_canary_receipt(observed, code, summary) -> None:
    """Publish no scanner-derived fields until the complete equality is proved."""
    if len(observed) != 2 or set(observed) != expected_observations():
        raise AssertionError("Align source canary identity equality failed")
    if (code, summary.get("status"), summary.get("mode"),
            summary.get("detected_finding_count"), summary.get("reviewed_nonsecret_count"),
            summary.get("finding_count")) != (0, "reviewed_nonsecret", "full_history", 2, 2, 0):
        raise AssertionError("Align source canary aggregate equality failed")
    print(json.dumps({
        "repository": "edithatogo/align", "source_revision": CONSUMER_REVISION,
        "scope": "complete_ancestry_of_pinned_commit_only", "source_digest_recomputed": True,
        "detected_finding_count": 2, "reviewed_nonsecret_count": 2, "finding_count": 0,
    }, sort_keys=True))


class AlignReviewRegistryTests(unittest.TestCase):
    def test_git_blob_proof_uses_the_native_nul_delimited_header(self) -> None:
        self.assertEqual(git_blob_identity(b"hello\n"), "ce013625030ba8dba906f756967f9e9ca394464a")

    def test_only_two_original_occurrences_are_registered(self) -> None:
        expected = {row[:-1] for row in expected_observations()}
        actual = {row for row in scanner.load_reviewed_findings() if row[0] == CONSUMER_REVISION}
        self.assertEqual(actual, expected)

    def test_all_prior_records_remain_semantically_identical_and_ordered(self) -> None:
        entries = json.loads(scanner.TRUSTED_REVIEWED_FINDINGS.read_text())["findings"]
        previous = json.dumps(entries[:304], sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        self.assertEqual(hashlib.sha256(previous.encode()).hexdigest(), PRIOR_RECORDS_DIGEST)
        # Later reviewed sources may follow this immutable registry prefix.
        self.assertGreaterEqual(len(entries), 306)
        self.assertLessEqual(scanner.TRUSTED_REVIEWED_FINDINGS.stat().st_size,
                             scanner.MAX_REVIEW_REGISTRY_BYTES)
        self.assertEqual(scanner.MAX_REVIEW_REGISTRY_BYTES, EXPECTED_REVIEW_REGISTRY_BYTES)


class AlignCanaryOutputTests(unittest.TestCase):
    def setUp(self) -> None:
        self.observed = sorted(expected_observations())
        self.summary = {"status": "reviewed_nonsecret", "mode": "full_history",
                        "detected_finding_count": 2, "reviewed_nonsecret_count": 2,
                        "finding_count": 0}

    def test_complete_equality_emits_only_the_fixed_aggregate(self) -> None:
        output = io.StringIO()
        with redirect_stdout(output):
            emit_verified_canary_receipt(self.observed, 0, self.summary)
        receipt = json.loads(output.getvalue())
        self.assertEqual(receipt["reviewed_nonsecret_count"], 2)
        self.assertEqual(receipt["finding_count"], 0)
        self.assertNotIn(VALUE_DIGEST, output.getvalue())
        self.assertNotIn("scripts/verify.py", output.getvalue())

    def test_changed_missing_or_duplicate_observations_emit_nothing(self) -> None:
        changed = list(self.observed)
        changed[0] = ("f" * 40, *changed[0][1:])
        for observed in (changed, self.observed[:-1], self.observed + self.observed[:1]):
            with self.subTest(case=len(observed)):
                output = io.StringIO()
                with redirect_stdout(output), self.assertRaisesRegex(
                    AssertionError, "^Align source canary identity equality failed$"
                ):
                    emit_verified_canary_receipt(observed, 0, self.summary)
                self.assertEqual(output.getvalue(), "")

    def test_failed_or_incomplete_aggregate_emits_nothing(self) -> None:
        for code, summary in ((1, self.summary), (0, {}),
                              (0, self.summary | {"finding_count": 1}),
                              (0, self.summary | {"reviewed_nonsecret_count": 1})):
            with self.subTest(code=code, fields=sorted(summary)):
                output = io.StringIO()
                with redirect_stdout(output), self.assertRaisesRegex(
                    AssertionError, "^Align source canary aggregate equality failed$"
                ):
                    emit_verified_canary_receipt(self.observed, code, summary)
                self.assertEqual(output.getvalue(), "")


@unittest.skipUnless(GITLEAKS_BINARY, "Verified Gitleaks binary required; set GITLEAKS_BINARY")
class AlignSyntheticGitleaksTests(RepositoryCase):
    def test_exact_history_manifest_staged_merge_and_neighbor_boundaries(self) -> None:
        # Invented public source only; production matched values are not fixtures.
        source_path = "scripts/tests/test_history_secrets.py"
        source = '"""Invented source-integrity control."""\ndef answer():\n    return 42\n'
        identifier = hashlib.sha256(source.encode()).hexdigest()
        path = "receipts/synthetic-source.json"
        body = json.dumps({"source_hashes": {source_path: identifier}}, indent=2) + "\n"
        line = next(n for n, text in enumerate(body.splitlines(), 1) if json.dumps(identifier) in text)
        for relative, contents in ((source_path, source), (path, body)):
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(contents)
        self.git("add", ".")
        self.git("commit", "--quiet", "-m", "Invented source-digest receipt")
        commit, branch = self.git("rev-parse", "HEAD"), self.git("branch", "--show-current")
        entry = {"commit": commit, "path": path, "rule_id": RULE, "line": line,
                 "value_sha256": hashlib.sha256(identifier.encode()).hexdigest(),
                 "reason": "Independently recomputable invented source-file checksum in a temporary fixture.",
                 "evidence_urls": ["https://github.com/example/project/commit/" + commit]}
        registry = self.directory / "align-synthetic-reviews.json"

        def scan_with(entries, staged=False):
            registry.write_text(json.dumps({"schema_version": 1, "findings": entries}))
            with patch.object(scanner, "TRUSTED_REVIEWED_FINDINGS", registry):
                result = self.scan(binary=GITLEAKS_BINARY,
                                   **({"staged": True} if staged else {"full_history": True}))
            self.assertNotIn(identifier, json.dumps(result[1]))
            return result

        code, summary = scan_with([])
        self.assertEqual((code, summary["finding_count"]), (1, 1))
        code, summary = scan_with([entry])
        self.assertEqual((code, summary["reviewed_nonsecret_count"], summary["finding_count"]), (0, 1, 0))
        for field, value in (("commit", "f" * 40), ("path", "elsewhere.json"),
                             ("rule_id", "github-pat"), ("line", line + 1),
                             ("value_sha256", "0" * 64)):
            with self.subTest(identity_field=field):
                code, summary = scan_with([entry | {field: value}])
                self.assertEqual((code, summary["reviewed_nonsecret_count"], summary["finding_count"]), (1, 0, 1))

        self.git("checkout", "--quiet", "-b", "synthetic-merge", self.base)
        self.git("merge", "--quiet", "--no-ff", "--no-edit", commit)
        code, summary = scan_with([entry])
        self.assertEqual((code, summary["detected_finding_count"], summary["reviewed_nonsecret_count"],
                          summary["finding_count"]), (1, 2, 1, 1))
        self.git("checkout", "--quiet", branch)
        self.git("branch", "-D", "synthetic-merge")
        self.git("reset", "--soft", self.base)
        code, summary = scan_with([entry], staged=True)
        self.assertEqual((code, summary["reviewed_nonsecret_count"], summary["finding_count"]), (1, 0, 1))
        self.git("reset", "--hard", commit)

        # A standard sha256sum manifest retains the same complete visible value.
        # Historical assignments remain detectable and require their exact review.
        self.git("rm", "--quiet", path)
        manifest = self.root / "source.sha256"
        manifest.write_text(f"{identifier}  {source_path}\n")
        self.git("add", "source.sha256")
        check = subprocess.run(["sha256sum", "--check", str(manifest)], cwd=self.root,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        self.assertEqual(check.returncode, 0)
        (self.root / source_path).write_text(source + "# Changed source\n")
        changed = subprocess.run(["sha256sum", "--check", str(manifest)], cwd=self.root,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        self.assertNotEqual(changed.returncode, 0)
        (self.root / source_path).write_text(source)
        code, summary = scan_with([entry], staged=True)
        self.assertEqual((code, summary["detected_finding_count"]), (0, 0))
        self.git("commit", "--quiet", "-m", "Use a standard cleartext checksum manifest")
        code, summary = scan_with([entry])
        self.assertEqual((code, summary["detected_finding_count"], summary["reviewed_nonsecret_count"],
                          summary["finding_count"]), (0, 1, 1, 0))
        neighbor = hashlib.sha256(b"unreviewed-align-credential-shaped-control").hexdigest()
        (self.root / "neighbor.txt").write_text("api_key = " + neighbor + "\n")
        self.git("add", "neighbor.txt")
        self.git("commit", "--quiet", "-m", "Additional unreviewed synthetic assignment")
        code, summary = scan_with([entry])
        self.assertEqual((code, summary["detected_finding_count"], summary["reviewed_nonsecret_count"],
                          summary["finding_count"]), (1, 2, 1, 1))
        self.assertNotIn(neighbor, json.dumps(summary))


@unittest.skipUnless(GITLEAKS_BINARY and os.environ.get("ALIGN_REVIEW_ROOT")
                     and os.environ.get("ALIGN_SOURCE_PROOF_ROOT"),
                     "Pinned public-source canary requires its isolated workflow inputs")
class AlignSourceCanaryTests(unittest.TestCase):
    def test_actual_scanner_identities_and_independent_source_digest(self) -> None:
        root = Path(os.environ["ALIGN_REVIEW_ROOT"])
        proof_root = Path(os.environ["ALIGN_SOURCE_PROOF_ROOT"])
        if (scanner.git_output(root, "rev-parse", "HEAD") != CONSUMER_REVISION
                or scanner.git_output(root, "rev-parse", "--is-shallow-repository") != "false"
                or scanner.git_output(root, "for-each-ref", "--format=%(refname)") != ""):
            raise AssertionError("Align canary source scope is invalid")
        proof = subprocess.run(["git", "-C", str(proof_root), "show",
                                PRODUCER_REVISION + ":scripts/secrets_scan.py"],
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                               timeout=60, check=True).stdout
        blob = git_blob_identity(proof)
        identifier = hashlib.sha256(proof).hexdigest()
        if (len(proof) != 18982 or blob != PRODUCER_BLOB
                or hashlib.sha256(identifier.encode()).hexdigest() != VALUE_DIGEST):
            raise AssertionError("Align canonical source digest proof failed")
        candidates = {(path, RULE, line, VALUE_DIGEST) for path, line, _ in KNOWN}
        observed = []
        original_matcher = scanner.is_reviewed_nonsecret

        def observe_known_public_values(finding, reviewed, *, enabled):
            if isinstance(finding, dict):
                value, commit = finding.get("Secret"), finding.get("Commit")
                if isinstance(value, str) and isinstance(commit, str):
                    key = (finding.get("File"), finding.get("RuleID"), finding.get("StartLine"),
                           hashlib.sha256(value.encode()).hexdigest())
                    if key in candidates and re.fullmatch(r"[0-9a-f]{40}", commit):
                        if len(observed) >= 4:
                            raise AssertionError("Align source canary has repeated observations")
                        source_blob = scanner.git_output(root, "rev-parse", commit + ":" + key[0])
                        if not re.fullmatch(r"[0-9a-f]{40}", source_blob):
                            raise AssertionError("Align source canary blob identity is invalid")
                        observed.append((commit, *key, source_blob))
            return original_matcher(finding, reviewed, enabled=enabled)

        with patch.object(scanner, "is_reviewed_nonsecret", observe_known_public_values):
            code, summary = scanner.scan(root, full_history=True, binary=GITLEAKS_BINARY)
        emit_verified_canary_receipt(observed, code, summary)


if __name__ == "__main__":
    unittest.main()
