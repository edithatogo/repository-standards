"""Exact public source-identity reviews; unrelated findings remain blocking."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import secrets_scan as scanner
from test_secrets_scan import GITLEAKS_BINARY, RepositoryCase

SOURCE_BASE = "e51b1cbc32897c55e0cef298d4f29d6c1a28c152"
SOURCE_HEAD = "3dd13872e0723b1464d26e496e47b661ee22cca2"
TESTED_MERGE = "f48ce1becb80b4295230c92490e382fcf5222fc8"
SOURCE_PATH = "conductor/readiness.json"
SOURCE_BLOB = "66c03b292d154a30a8d678ad2cd566030b38ff10"
SOURCE_DIGEST = "406fb435f9ce7882798668f4342e2e98a1697e72a364d46f801ae0e72b18e34c"
RULE = "generic-api-key"
VALUE_DIGESTS = {
    903: "16cde04ae7487c03df5859156a2bbd7b9c22fcd5d3ff62a0b2a2f5faa723d438",
    904: "e84d189e4dffb29a4449066330dcb88ac882daf19f32896a7f644eaa87a501d9",
}
IDENTITIES = {
    (SOURCE_HEAD, SOURCE_PATH, RULE, line, digest)
    for line, digest in VALUE_DIGESTS.items()
}
PRODUCER_HEAD = "cca3690b1301ed76f9af21768a6bb32a7779d4ba"
PRODUCER_TESTED_MERGE = "019e8670138cefc9caa391fbc958d9712a452a11"
PRODUCER_PATH = "privacy/glkvm-source-identity-review-20261229.json"
PRODUCER_IDENTITY = (
    PRODUCER_HEAD, PRODUCER_PATH, RULE, 302,
    "3d3c82ec0392e4005bdfe6f129b44ca3525c79cc513065a6ad41ce40b0262a4e",
)


class GlkvmSourceRegistryTests(unittest.TestCase):
    def test_only_two_original_occurrences_are_registered(self) -> None:
        actual = {
            identity
            for identity in scanner.load_reviewed_findings()
            if identity[0] in {SOURCE_HEAD, TESTED_MERGE}
        }
        self.assertEqual(actual, IDENTITIES)

    def test_prior_entries_and_registry_cap_remain_unchanged(self) -> None:
        raw = scanner.TRUSTED_REVIEWED_FINDINGS.read_bytes()
        entries = json.loads(raw)["findings"]
        prior = json.dumps(
            entries[:448], sort_keys=True, separators=(",", ":"), ensure_ascii=True
        ).encode()
        self.assertEqual(
            hashlib.sha256(prior).hexdigest(),
            "b89bb2b9b972c7d305915a141daf68b5a3f74dfeabd4f2f1f73dcafa47a8642b",
        )
        received_prefix = json.dumps(
            entries[:449], sort_keys=True, separators=(",", ":"), ensure_ascii=True
        ).encode()
        self.assertEqual(
            hashlib.sha256(received_prefix).hexdigest(),
            "a913b84c0dada7aa03afeddb2230b599d3be1dc4ce996bf0940c1271ec6ce490",
        )
        # The old candidate placed the two GL records before the producer
        # prerequisite. Preserve that historical identity without reordering
        # the independently received 449-entry prefix.
        prior_candidate = json.dumps(
            entries[:448] + entries[449:451],
            sort_keys=True, separators=(",", ":"), ensure_ascii=True,
        ).encode()
        self.assertEqual(
            hashlib.sha256(prior_candidate).hexdigest(),
            "602aa77e3707eac2f5b9809b32054a3e2ab3b914ade15bdbba19a2543c34aeeb",
        )
        self.assertEqual(scanner.MAX_REVIEW_REGISTRY_BYTES, 768 * 1024)
        self.assertLessEqual(len(raw), 768 * 1024)

    def test_only_original_producer_scanner_identity_is_registered(self) -> None:
        actual = {
            identity
            for identity in scanner.load_reviewed_findings()
            if identity[0] in {PRODUCER_HEAD, PRODUCER_TESTED_MERGE}
        }
        self.assertEqual(actual, {PRODUCER_IDENTITY})

    def test_historical_controls_and_reviewed_transition_recompute(self) -> None:
        root = scanner.TRUSTED_REVIEWED_FINDINGS.parent.parent
        historical = (root / PRODUCER_PATH).read_bytes()
        historical_identity = "sha256:" + hashlib.sha256(historical).hexdigest()
        self.assertEqual(
            historical_identity,
            "sha256:26f640ba560541c807309890c484c1df1887e039a2e187508deef706dac08ded",
        )
        record = json.loads(historical)
        receiving = json.loads(
            (root / "privacy/models-lang-greedy-receiving-review-20261230.json").read_bytes()
        )["control_identity_transition"]
        self.assertEqual(receiving["historical_review"], PRODUCER_PATH)
        self.assertEqual(receiving["historical_review_sha256"], historical_identity)
        changed = receiving["changed_controls"]
        self.assertEqual(
            set(changed), {"scripts/secrets_scan.py", "privacy/reviewed-merge-copies.json"}
        )
        transition = json.loads(
            (root / "privacy/models-lang-prompt-source-review-20261230.json").read_bytes()
        )["control_identity_transition"]
        self.assertEqual(transition["previous_review"],
                         "privacy/models-lang-greedy-receiving-review-20261230.json")
        self.assertEqual(transition["previous_review_sha256"],
                         "sha256:" + hashlib.sha256((root / transition["previous_review"]).read_bytes()).hexdigest())
        self.assertEqual(set(transition["changed_controls"]), set(changed))
        current_review = json.loads(
            (root / "privacy/conflict-reconciliation-receiving-review-20261230.json").read_bytes()
        )["control_identity_transition"]
        self.assertEqual(current_review["previous_review"],
                         "privacy/models-lang-prompt-source-review-20261230.json")
        self.assertEqual(current_review["previous_review_sha256"],
                         "sha256:" + hashlib.sha256((root / current_review["previous_review"]).read_bytes()).hexdigest())
        self.assertEqual(set(current_review["changed_controls"]),
                         {"privacy/reviewed-merge-copies.json"})
        resource_review = json.loads(
            (root / "privacy/conflict-resource-control-review-20261231.json").read_bytes()
        )["control_identity_transition"]
        self.assertEqual(resource_review["previous_review"],
                         "privacy/conflict-reconciliation-receiving-review-20261230.json")
        self.assertEqual(resource_review["previous_review_sha256"],
                         "sha256:" + hashlib.sha256((root / resource_review["previous_review"]).read_bytes()).hexdigest())
        self.assertEqual(set(resource_review["changed_controls"]),
                         {"privacy/reviewed-merge-copies.json"})
        c6d_review = json.loads(
            (root / "privacy/models-lang-c6d402b5-review-20261231.json").read_bytes()
        )["control_identity_transition"]
        self.assertEqual(c6d_review["previous_review"],
                         "privacy/conflict-resource-control-review-20261231.json")
        self.assertEqual(c6d_review["previous_review_sha256"],
                         "sha256:" + hashlib.sha256((root / c6d_review["previous_review"]).read_bytes()).hexdigest())
        self.assertEqual(set(c6d_review["changed_controls"]),
                         {"scripts/secrets_scan.py"})
        voiage_review = json.loads(
            (root / "privacy/voiage-1499-1500-review-20261231.json").read_bytes()
        )["control_identity_transition"]
        self.assertEqual(voiage_review["previous_review"],
                         "privacy/models-lang-c6d402b5-review-20261231.json")
        self.assertEqual(voiage_review["previous_review_sha256"],
                         "sha256:" + hashlib.sha256((root / voiage_review["previous_review"]).read_bytes()).hexdigest())
        self.assertEqual(set(voiage_review["changed_controls"]),
                         {"privacy/reviewed-privacy-findings.json"})
        de_review = json.loads(
            (root / "privacy/digitalequity-339-345-review-20261231.json").read_bytes()
        )["control_identity_transition"]
        self.assertEqual(de_review["previous_review"],
                         "privacy/voiage-1499-1500-review-20261231.json")
        self.assertEqual(de_review["previous_review_sha256"],
                         "sha256:" + hashlib.sha256((root / de_review["previous_review"]).read_bytes()).hexdigest())
        self.assertEqual(set(de_review["changed_controls"]), set())
        rv_review = json.loads(
            (root / "privacy/rare-venomics-566-review-20270101.json").read_bytes()
        )["control_identity_transition"]
        self.assertEqual(rv_review["previous_review"],
                         "privacy/digitalequity-339-345-review-20261231.json")
        self.assertEqual(rv_review["previous_review_sha256"],
                         "sha256:" + hashlib.sha256((root / rv_review["previous_review"]).read_bytes()).hexdigest())
        self.assertEqual(set(rv_review["changed_controls"]), set())
        synth_review = json.loads(
            (root / "privacy/synthetic-pr-merge-control-review-20270102.json").read_bytes()
        )["control_identity_transition"]
        self.assertEqual(synth_review["previous_review"],
                         "privacy/rare-venomics-566-review-20270101.json")
        self.assertEqual(synth_review["previous_review_sha256"],
                         "sha256:" + hashlib.sha256((root / synth_review["previous_review"]).read_bytes()).hexdigest())
        self.assertEqual(set(synth_review["changed_controls"]),
                         {"scripts/secrets_scan.py"})
        rc_review = json.loads(
            (root / "privacy/rcagent-392-presidio-review-20270102.json").read_bytes()
        )["control_identity_transition"]
        self.assertEqual(rc_review["previous_review"],
                         "privacy/synthetic-pr-merge-control-review-20270102.json")
        self.assertEqual(rc_review["previous_review_sha256"],
                         "sha256:" + hashlib.sha256((root / rc_review["previous_review"]).read_bytes()).hexdigest())
        self.assertEqual(set(rc_review["changed_controls"]),
                         {"privacy/reviewed-privacy-findings.json"})
        rc397_review = json.loads(
            (root / "privacy/rcagent-397-evidence-review-20270103.json").read_bytes()
        )["control_identity_transition"]
        self.assertEqual(rc397_review["previous_review"],
                         "privacy/rcagent-392-presidio-review-20270102.json")
        self.assertEqual(rc397_review["previous_review_sha256"],
                         "sha256:" + hashlib.sha256((root / rc397_review["previous_review"]).read_bytes()).hexdigest())
        self.assertEqual(set(rc397_review["changed_controls"]),
                         {"privacy/reviewed-privacy-findings.json"})
        de345_review = json.loads(
            (root / "privacy/digitalequity-345-squash-review-20270102.json").read_bytes()
        )["control_identity_transition"]
        self.assertEqual(de345_review["previous_review"],
                         "privacy/synthetic-pr-merge-control-review-20270102.json")
        self.assertEqual(de345_review["previous_review_sha256"],
                         "sha256:" + hashlib.sha256((root / de345_review["previous_review"]).read_bytes()).hexdigest())
        self.assertEqual(set(de345_review["changed_controls"]), set())
        de351_review = json.loads(
            (root / "privacy/digitalequity-351-frozen-controls-review-20270102.json").read_bytes()
        )["control_identity_transition"]
        self.assertEqual(de351_review["previous_review"],
                         "privacy/digitalequity-345-squash-review-20270102.json")
        self.assertEqual(de351_review["previous_review_sha256"],
                         "sha256:" + hashlib.sha256((root / de351_review["previous_review"]).read_bytes()).hexdigest())
        self.assertEqual(set(de351_review["changed_controls"]), set())
        de_pbs_review = json.loads(
            (root / "privacy/digitalequity-pbs-key-review-20270102.json").read_bytes()
        )["control_identity_transition"]
        self.assertEqual(de_pbs_review["previous_review"],
                         "privacy/digitalequity-351-frozen-controls-review-20270102.json")
        self.assertEqual(de_pbs_review["previous_review_sha256"],
                         "sha256:" + hashlib.sha256((root / de_pbs_review["previous_review"]).read_bytes()).hexdigest())
        self.assertEqual(set(de_pbs_review["changed_controls"]), set())
        for path, identity in record["unchanged_controls"].items():
            with self.subTest(path=path):
                self.assertTrue(identity.startswith("sha256:"), "Untyped content identity")
                if path in changed:
                    self.assertEqual(changed[path]["previous"], identity)
                    identity = changed[path]["current"]
                    self.assertTrue(identity.startswith("sha256:"), "Untyped current identity")
                    latest = transition["changed_controls"][path]
                    self.assertEqual(latest["previous"], identity)
                    identity = latest["current"]
                    self.assertTrue(identity.startswith("sha256:"), "Untyped reviewed transition")
                    if path in current_review["changed_controls"]:
                        latest = current_review["changed_controls"][path]
                        self.assertEqual(latest["previous"], identity)
                        identity = latest["current"]
                        self.assertTrue(identity.startswith("sha256:"), "Untyped current control review")
                    if path in resource_review["changed_controls"]:
                        latest = resource_review["changed_controls"][path]
                        self.assertEqual(latest["previous"], identity)
                        identity = latest["current"]
                        self.assertTrue(identity.startswith("sha256:"), "Untyped resource control review")
                if path in c6d_review["changed_controls"]:
                    latest = c6d_review["changed_controls"][path]
                    self.assertEqual(latest["previous"], identity)
                    identity = latest["current"]
                    self.assertTrue(identity.startswith("sha256:"), "Untyped c6d402b5 control review")
                if path in voiage_review["changed_controls"]:
                    latest = voiage_review["changed_controls"][path]
                    self.assertEqual(latest["previous"], identity)
                    identity = latest["current"]
                    self.assertTrue(identity.startswith("sha256:"), "Untyped voiage control review")
                if path in synth_review["changed_controls"]:
                    latest = synth_review["changed_controls"][path]
                    self.assertEqual(latest["previous"], identity)
                    identity = latest["current"]
                    self.assertTrue(identity.startswith("sha256:"), "Untyped synthetic PR merge control review")
                if path in rc_review["changed_controls"]:
                    latest = rc_review["changed_controls"][path]
                    self.assertEqual(latest["previous"], identity)
                    identity = latest["current"]
                    self.assertTrue(identity.startswith("sha256:"), "Untyped rcagent-392 control review")
                if path in rc397_review["changed_controls"]:
                    latest = rc397_review["changed_controls"][path]
                    self.assertEqual(latest["previous"], identity)
                    identity = latest["current"]
                    self.assertTrue(identity.startswith("sha256:"), "Untyped rcagent-397 evidence review")
                self.assertTrue(
                    identity == "sha256:" + hashlib.sha256((root / path).read_bytes()).hexdigest(),
                    "Control source differs from its explicit current review",
                )


@unittest.skipUnless(GITLEAKS_BINARY, "Verified Gitleaks binary not available")
class GlkvmSourceNativeTests(RepositoryCase):
    def test_exact_partial_mismatch_staged_merge_and_neighbor_controls(self) -> None:
        # Only invented values enter this disposable fixture, never source matches.
        body = b"Invented source file for exact review regression.\n"
        source_file = self.directory / "invented-source"
        source_file.write_bytes(body)
        values = [
            self.git("hash-object", str(source_file)),
            hashlib.sha256(body).hexdigest(),
        ]
        fields = ("credential_blob", "credential_sha256")
        target = self.root / SOURCE_PATH
        target.parent.mkdir(parents=True)
        target.write_text(
            "\n" * 901 + "{\n"
            + f'"{fields[0]}": "{values[0]}",\n'
            + f'"{fields[1]}": "{values[1]}"\n}}\n'
        )
        self.git("add", ".")
        self.git("commit", "--quiet", "-m", "Invented source identity receipt")
        commit = self.git("rev-parse", "HEAD")
        branch = self.git("branch", "--show-current")
        entries = [
            {
                "commit": commit, "path": SOURCE_PATH, "rule_id": RULE,
                "line": line, "value_sha256": hashlib.sha256(value.encode()).hexdigest(),
                "reason": "Invented source identity in a disposable regression fixture.",
                "evidence_urls": ["https://github.com/example/project/commit/" + commit],
            }
            for line, value in zip((903, 904), values, strict=True)
        ]
        registry = self.directory / "glkvm-reviews.json"

        def scan_with(reviews, *, staged=False):
            registry.write_text(json.dumps({"schema_version": 1, "findings": reviews}))
            with patch.object(scanner, "TRUSTED_REVIEWED_FINDINGS", registry):
                code, summary = self.scan(
                    binary=GITLEAKS_BINARY,
                    **({"staged": True} if staged else {"base": self.base}),
                )
            for value in values:
                self.assertNotIn(value, json.dumps(summary))
            return (
                code, summary["detected_finding_count"],
                summary["reviewed_nonsecret_count"], summary["finding_count"],
            )

        self.assertEqual(scan_with([]), (1, 2, 0, 2))
        self.assertEqual(scan_with(entries[:1]), (1, 2, 1, 1))
        self.assertEqual(scan_with(entries), (0, 2, 2, 0))
        for field, replacement in (
            ("commit", "f" * 40), ("path", "other.json"), ("rule_id", "github-pat"),
            ("line", 902), ("value_sha256", "0" * 64),
        ):
            with self.subTest(field=field):
                self.assertEqual(
                    scan_with([entries[0] | {field: replacement}, entries[1]]),
                    (1, 2, 1, 1),
                )
        self.git("checkout", "--quiet", "-b", "unreviewed-merge", self.base)
        self.git("merge", "--quiet", "--no-ff", "--no-edit", commit)
        self.assertEqual(scan_with(entries), (1, 4, 2, 2))
        self.git("checkout", "--quiet", branch)
        self.git("branch", "-D", "unreviewed-merge")
        self.git("reset", "--soft", self.base)
        self.assertEqual(scan_with(entries, staged=True), (1, 2, 0, 2))
        self.git("reset", "--hard", commit)

        current = target.read_text()
        for prefix, value in zip(("git-blob:", "sha256:"), values, strict=True):
            current = current.replace('"' + value + '"', '"' + prefix + value + '"')
        target.write_text(current)
        self.git("add", ".")
        self.assertEqual(scan_with(entries, staged=True), (0, 0, 0, 0))
        self.git("commit", "--quiet", "-m", "Explicit content identity representation")
        self.assertEqual(scan_with(entries), (0, 2, 2, 0))

        neighbor = hashlib.sha256(b"invented unreviewed neighbor").hexdigest()
        (self.root / "neighbor.env").write_text("API_KEY=" + neighbor + "\n")
        self.git("add", ".")
        self.git("commit", "--quiet", "-m", "Unreviewed neighboring credential pattern")
        self.assertEqual(scan_with(entries), (1, 3, 2, 1))


@unittest.skipUnless(
    GITLEAKS_BINARY and os.environ.get("GLKVM_SOURCE_REVIEW_ROOT"),
    "Pinned source replay not requested; set GLKVM_SOURCE_REVIEW_ROOT",
)
class GlkvmSourceCanaryTests(unittest.TestCase):
    def test_public_source_derivation_and_original_merge_admission_boundaries(self) -> None:
        root = Path(os.environ["GLKVM_SOURCE_REVIEW_ROOT"]).resolve(strict=True)
        for args, expected in (
            (("rev-parse", "HEAD"), SOURCE_HEAD),
            (("rev-parse", "--is-shallow-repository"), "false"),
            (("for-each-ref", "--format=%(refname)"), ""),
            (("rev-parse", SOURCE_HEAD + ":" + SOURCE_PATH), SOURCE_BLOB),
            (("rev-parse", TESTED_MERGE + ":" + SOURCE_PATH), SOURCE_BLOB),
            (("show", "--no-patch", "--format=%P", TESTED_MERGE),
             SOURCE_BASE + " " + SOURCE_HEAD),
        ):
            self.assertTrue(scanner.git_output(root, *args) == expected, "Pinned source changed")

        source = scanner.git_bytes(root, "cat-file", "blob", SOURCE_HEAD + ":ipkvm/src/creds.rs")
        self.assertEqual(len(source), 6311)
        with tempfile.TemporaryDirectory(prefix="public-source-identity-") as directory:
            source_file = Path(directory) / "source"
            source_file.write_bytes(source)
            content_ids = [
                scanner.git_output(root, "hash-object", str(source_file)),
                hashlib.sha256(source).hexdigest(),
            ]
        readiness = scanner.git_bytes(root, "cat-file", "blob", SOURCE_HEAD + ":" + SOURCE_PATH)
        self.assertEqual(hashlib.sha256(readiness).hexdigest(), SOURCE_DIGEST)
        for line, field, content_id in zip(
            (903, 904), ("credential_blob", "credential_sha256"), content_ids, strict=True
        ):
            value = json.loads("{" + readiness.decode().splitlines()[line - 1].strip().rstrip(",") + "}")
            self.assertTrue(value[field] == content_id, "Public source identity does not recompute")
            self.assertEqual(hashlib.sha256(content_id.encode()).hexdigest(), VALUE_DIGESTS[line])

        reviewed = scanner.load_reviewed_findings()
        original_matcher = scanner.is_reviewed_nonsecret

        def scan_scope(*, head=SOURCE_HEAD, with_reviews=True, full_history=False):
            observed = []

            def observe(finding, entries, *, enabled):
                identity = scanner.finding_identity(finding)
                if identity and identity[0] in {SOURCE_HEAD, TESTED_MERGE}:
                    self.assertTrue(identity[1] == SOURCE_PATH and identity[2] == RULE)
                    self.assertTrue(VALUE_DIGESTS.get(identity[3]) == identity[4])
                    observed.append(identity)
                return original_matcher(finding, entries, enabled=enabled)

            with (
                patch.object(scanner, "is_reviewed_nonsecret", observe),
                patch.object(scanner, "load_reviewed_findings", return_value=(
                    reviewed if with_reviews else reviewed - IDENTITIES
                )),
            ):
                code, summary = scanner.scan(
                    root, binary=GITLEAKS_BINARY, head=head,
                    **({"full_history": True} if full_history else {"base": SOURCE_BASE}),
                )
            expected = IDENTITIES if head == SOURCE_HEAD else IDENTITIES | {
                (TESTED_MERGE, *identity[1:]) for identity in IDENTITIES
            }
            self.assertEqual(len(observed), len(expected))
            self.assertEqual(set(observed), expected)
            return (code, summary["detected_finding_count"],
                    summary["reviewed_nonsecret_count"], summary["finding_count"])

        self.assertEqual(scan_scope(with_reviews=False, full_history=True), (1, 3, 1, 2))
        self.assertEqual(scan_scope(full_history=True), (0, 3, 3, 0))
        self.assertEqual(scan_scope(head=TESTED_MERGE), (1, 4, 2, 2))


if __name__ == "__main__":
    unittest.main()
