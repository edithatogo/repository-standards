"""Digital Equity's two exact source roles and a separate native merge canary."""

from __future__ import annotations

from contextlib import redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import secrets_scan as scanner
from test_secrets_scan import EXPECTED_REVIEW_REGISTRY_BYTES, GITLEAKS_BINARY


SOURCE = "742bfb5381011ccde018887455d9490dfbdbe786"
BASE = "f257b1e79e4634b9c8d93042a2c7187ef021fa46"
PREFIX_DIGEST = "bd1ba26142c14e10ea44186f22f7a404cf07b75b35e59db1c92d0debddaaac49"
RULE = "generic-api-key"
KNOWN = (
    ("4eec48abbad4abcacf22bcf9eb215a6283f9bfc9",
     "conductor/verification/continuation-20261219/shared-runtime.json", 218,
     "4d8b18ade9dbc0a80c22bee37f3e49308b4fd6910c56607f58b3e1e85bc1c933",
     "b2561e8b8703564e0823f3666a20e4f6a5803f78",
     "4ab1b7dac1fc6c74ec80fed7cf87c5f3e0b8f027",
     "05541877a62da6de76ee2de8c9e8493d5d7ee90f2157e3fd8abf7de9d32816b8", 218),
    ("a6bb43266398a3108607a0dca94865fd1c44aae9", "conductor/sources.md", 965,
     "40f19a42aaaf227c3d3044914d85186c56776894aa2f179314effc8c34157677",
     "b7f965ac7d9358688f8838574bfdcf8c84356849",
     "029898dac535e9860520cb37b8a92db4da017420",
     "b60e25e4bf088ebb84f39737445bf37cee64b04860004150cb896c2da19c1094", 991),
)


def expected_observations(merge):
    return {(commit, path, RULE, line, digest, original_blob)
            for commit, path, line, digest, original_blob, _, _, _ in KNOWN} | {
                (merge, path, RULE, source_line, digest, source_blob)
                for _, path, _, digest, _, source_blob, _, source_line in KNOWN}


def emit_verified_receipt(observed, merge, code, summary):
    if len(observed) != 4 or set(observed) != expected_observations(merge):
        raise AssertionError("Digital Equity source canary identity equality failed")
    if (code, summary.get("status"), summary.get("mode"),
            summary.get("detected_finding_count"), summary.get("reviewed_nonsecret_count"),
            summary.get("finding_count")) != (0, "reviewed_nonsecret", "commit_range", 4, 4, 0):
        raise AssertionError("Digital Equity source canary aggregate equality failed")
    print(json.dumps({
        "repository": "edithatogo/digitalequity", "source_revision": SOURCE,
        "base_revision": BASE, "tested_merge": merge,
        "scope": "isolated_native_merge_of_pinned_source_and_base",
        "detected_finding_count": 4, "reviewed_nonsecret_count": 4, "finding_count": 0,
        "original_runtime_log_reproduced": False, "runtime_requalified": False,
        "consumer_receiving_claimed": False,
    }, sort_keys=True))


class DigitalEquityReviewTests(unittest.TestCase):
    def test_two_original_entries_preserve_all_307_prior_records(self) -> None:
        records = json.loads(scanner.TRUSTED_REVIEWED_FINDINGS.read_bytes())["findings"]
        prefix = json.dumps(records[:307], sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        self.assertEqual(hashlib.sha256(prefix.encode()).hexdigest(), PREFIX_DIGEST)
        self.assertGreaterEqual(len(records), 309)
        actual = {row for row in scanner.load_reviewed_findings() if row[0] in {r[0] for r in KNOWN}}
        self.assertEqual(actual, {(commit, path, RULE, line, digest)
                                 for commit, path, line, digest, _, _, _, _ in KNOWN})
        self.assertLessEqual(
            scanner.TRUSTED_REVIEWED_FINDINGS.stat().st_size, EXPECTED_REVIEW_REGISTRY_BYTES
        )
        self.assertEqual(scanner.MAX_REVIEW_REGISTRY_BYTES, EXPECTED_REVIEW_REGISTRY_BYTES)

    def test_merge_sources_bind_both_complete_files_and_original_reviews(self) -> None:
        expected = {((commit, path, RULE, line, digest), SOURCE, blob, sha256, source_line)
                    for commit, path, line, digest, _, blob, sha256, source_line in KNOWN}
        actual = {row for row in scanner.load_reviewed_merge_copies(scanner.load_reviewed_findings())
                  if row[0][0] in {entry[0] for entry in KNOWN}}
        self.assertEqual(actual, expected)
        self.assertEqual(scanner.MAX_MERGE_COPY_REGISTRY_BYTES, 560 * 1024)

    def test_unavailable_original_log_and_runtime_boundary_remain_explicit(self) -> None:
        records = json.loads(scanner.TRUSTED_REVIEWED_FINDINGS.read_bytes())["findings"]
        reason = next(row["reason"] for row in records if row["commit"] == KNOWN[0][0])
        self.assertIn("Original 49-test log unavailable", reason)
        self.assertIn("no preimage reproduction or renewed runtime qualification", reason)

    def test_only_complete_agreement_emits_fixed_aggregate_evidence(self) -> None:
        merge = "f" * 40
        observed = sorted(expected_observations(merge))
        summary = {"status": "reviewed_nonsecret", "mode": "commit_range",
                   "detected_finding_count": 4, "reviewed_nonsecret_count": 4, "finding_count": 0}
        output = io.StringIO()
        with redirect_stdout(output):
            emit_verified_receipt(observed, merge, 0, summary)
        receipt = json.loads(output.getvalue())
        self.assertFalse(receipt["original_runtime_log_reproduced"])
        self.assertFalse(receipt["consumer_receiving_claimed"])
        for _, path, _, digest, _, _, _, _ in KNOWN:
            self.assertNotIn(path, output.getvalue())
            self.assertNotIn(digest, output.getvalue())
        for observations, code, result in ((observed[:-1], 0, summary),
                                           (observed + observed[:1], 0, summary),
                                           (observed, 1, summary),
                                           (observed, 0, summary | {"finding_count": 1})):
            output = io.StringIO()
            with redirect_stdout(output), self.assertRaises(AssertionError):
                emit_verified_receipt(observations, merge, code, result)
            self.assertEqual(output.getvalue(), "")


@unittest.skipUnless(GITLEAKS_BINARY and os.environ.get("DIGITAL_EQUITY_REVIEW_ROOT"),
                     "Exact source checkout and verified Gitleaks binary required")
class DigitalEquitySourceCanary(unittest.TestCase):
    def test_pinned_source_and_real_merge_have_only_the_four_reviewed_findings(self) -> None:
        source = Path(os.environ["DIGITAL_EQUITY_REVIEW_ROOT"]).resolve()
        if (scanner.git_output(source, "rev-parse", "HEAD") != SOURCE
                or scanner.git_output(source, "rev-parse", "--is-shallow-repository") != "false"):
            raise AssertionError("Digital Equity source canary checkout identity failed")
        for _, path, _, _, _, blob, digest, _ in KNOWN:
            raw = scanner.git_bytes(source, "show", SOURCE + ":" + path)
            actual_blob = scanner.git_output(source, "rev-parse", SOURCE + ":" + path)
            if actual_blob != blob or hashlib.sha256(raw).hexdigest() != digest:
                raise AssertionError("Digital Equity source canary source blob proof failed")
        with tempfile.TemporaryDirectory(prefix="digitalequity-merge-canary-") as directory:
            root = Path(directory)

            def git(*args):
                result = subprocess.run(
                    ["git", "-C", str(root), "-c", "commit.gpgSign=false",
                     "-c", "user.name=Synthetic Review", "-c", "user.email=fixture@example.invalid", *args],
                    env=scanner.clean_environment(), stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL, check=False, timeout=120,
                )
                if result.returncode:
                    raise AssertionError("Digital Equity source canary Git preparation failed")
                return result.stdout.decode().strip()

            git("init", "--quiet")
            git("fetch", "--quiet", "--no-tags", "--no-recurse-submodules", str(source), SOURCE)
            git("checkout", "--quiet", "--detach", BASE)
            git("merge", "--quiet", "--no-ff", "--no-edit", SOURCE)
            merge = git("rev-parse", "HEAD")
            expected = expected_observations(merge)
            observed = []
            original_matcher = scanner.is_reviewed_nonsecret

            def observe_known_values(finding, reviewed, *, enabled):
                identity = scanner.finding_identity(finding)
                if identity is not None and any(row[:5] == identity for row in expected):
                    blob = scanner.git_output(root, "rev-parse", identity[0] + ":" + identity[1])
                    observed.append((*identity, blob))
                return original_matcher(finding, reviewed, enabled=enabled)

            with patch.object(scanner, "is_reviewed_nonsecret", observe_known_values):
                code, summary = scanner.scan(root, base=BASE, head=merge, binary=GITLEAKS_BINARY)
            emit_verified_receipt(observed, merge, code, summary)


if __name__ == "__main__":
    unittest.main()
