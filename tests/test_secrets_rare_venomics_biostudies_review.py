"""Two immutable public BioStudies source references and their rejection controls."""

import hashlib
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

import secrets_scan as scanner
from test_secrets_scan import EXPECTED_REVIEW_REGISTRY_BYTES, GITLEAKS_BINARY, RepositoryCase


BASE = "a1a0c9ccb8b212b0749b152469af5f7362abd408"
ORIGINAL = "c83f449d9552c76c4877328ac6a8afb92273a099"
PR_HEAD = "588aaca56f36b4273045d6d74a6394957e216b38"
TEMPORARY_MERGE = "96098a15ec2c7e8bef271cc1f719aae4c14cac33"
EARLIER = "66feb3bd6c807fc71b86689975454cfbfda42cf4"
RECEIPT = (
    "research/qualification/bronze-backup-reconciliation-2026-12-19/"
    "pmc-supplement-byte-receiving.json"
)
DIRECTORY = "research/qualification/pmc-published-original-scope-2026-12-27/"
FILES = (
    (DIRECTORY + "source-review.json", 325, "e6e2043b5cbede170d9fad27e3c86cf1f064f4b9"),
    (DIRECTORY + "scope-adoption.pending.json", 134, "790599c675e82dae931edfc3b3b08f47188061d6"),
)
DIGEST = "1a8404c35c434857b26e592537094386bdcced2684b8595ed49bc8f20a2732af"
RULE = "generic-api-key"
IDENTITIES = {(ORIGINAL, path, RULE, line, DIGEST) for path, line, _ in FILES}
SOURCE = os.environ.get("RARE_VENOMICS_BIOSTUDIES_ROOT")


class BioStudiesRegistryTests(unittest.TestCase):
    def test_preserve_prior_records_and_bind_only_original_coordinates(self):
        rows = json.loads(scanner.TRUSTED_REVIEWED_FINDINGS.read_bytes())["findings"]
        previous = json.dumps(rows[:368], sort_keys=True, separators=(",", ":"))
        self.assertEqual(
            hashlib.sha256(previous.encode()).hexdigest(),
            "3d7c90ae19762b711487548de6e985e8f8049d703d633fb112ec055690c2938e",
        )
        self.assertLessEqual(
            scanner.TRUSTED_REVIEWED_FINDINGS.stat().st_size, EXPECTED_REVIEW_REGISTRY_BYTES
        )
        reviews = scanner.load_reviewed_findings()
        self.assertTrue({r for r in reviews if r[0] in {ORIGINAL, TEMPORARY_MERGE}} == IDENTITIES)
        copies = scanner.load_reviewed_merge_copies(reviews)
        self.assertFalse(any(r[0] in IDENTITIES for r in copies))


@unittest.skipUnless(SOURCE and GITLEAKS_BINARY, "Pinned BioStudies source and native tool required")
class BioStudiesSourceTests(unittest.TestCase):
    def test_public_source_role_and_every_coordinate(self):
        root = Path(SOURCE).resolve(strict=True)

        def git(*args):
            return scanner.git_output(root, *args)

        self.assertEqual(git("rev-parse", "--is-shallow-repository"), "false")
        self.assertEqual(git("show", "-s", "--format=%P", ORIGINAL), BASE)
        self.assertEqual(git("show", "-s", "--format=%P", TEMPORARY_MERGE), BASE + " " + PR_HEAD)
        self.assertEqual(git("merge-base", ORIGINAL, PR_HEAD), ORIGINAL)
        self.assertEqual(git("merge-base", EARLIER, BASE), EARLIER)
        receipt = json.loads(git("show", EARLIER + ":" + RECEIPT))
        reviews = scanner.load_reviewed_findings()
        for path, line, blob in FILES:
            for revision in (ORIGINAL, TEMPORARY_MERGE):
                self.assertEqual(git("rev-parse", revision + ":" + path), blob)
            row = git("show", ORIGINAL + ":" + path).splitlines()[line - 1].strip().rstrip(",")
            value = json.loads("{" + row + "}")["biostudies_accession"]
            self.assertTrue(hashlib.sha256(value.encode()).hexdigest() == DIGEST)
            matches = [r for r in receipt["objects"] if "S-E" + r["pmcid"] == value]
            self.assertEqual(len(matches), 1)
            obj = matches[0]
            url = "https://www.ebi.ac.uk/biostudies/files/" + value + "/" + obj["name"]
            self.assertTrue(obj["source_url"] == url)
            self.assertTrue(obj["effective_url"].endswith("/" + value + "/Files/" + obj["name"]))
            finding = dict(Commit=ORIGINAL, File=path, RuleID=RULE, StartLine=line, Secret=value)
            self.assertTrue(scanner.is_reviewed_nonsecret(finding, reviews, enabled=True))
            self.assertFalse(scanner.is_reviewed_nonsecret(finding, reviews, enabled=False))
            changes = dict(Commit=TEMPORARY_MERGE, File=path + ".copy", RuleID="another-rule",
                           StartLine=line + 1, Secret=value + "0")
            for field, different in changes.items():
                self.assertFalse(scanner.is_reviewed_nonsecret(
                    {**finding, field: different}, reviews, enabled=True
                ))

    def test_native_range_partial_review_and_reviewed_synthetic_merge(self):
        root = Path(SOURCE).resolve(strict=True)
        reviews = scanner.load_reviewed_findings()

        def counts(head):
            code, result = scanner.scan(root, base=BASE, head=head, binary=GITLEAKS_BINARY)
            return (code, result["detected_finding_count"],
                    result["reviewed_nonsecret_count"], result["finding_count"])

        with patch.object(scanner, "load_reviewed_findings", return_value=reviews - IDENTITIES):
            self.assertEqual(counts(ORIGINAL), (1, 2, 0, 2))
        for missing in IDENTITIES:
            with patch.object(scanner, "load_reviewed_findings", return_value=reviews - {missing}):
                self.assertEqual(counts(ORIGINAL), (1, 2, 1, 1))
        self.assertEqual(counts(ORIGINAL), (0, 2, 2, 0))
        self.assertEqual(counts(TEMPORARY_MERGE), (0, 4, 4, 0))


@unittest.skipUnless(SOURCE and GITLEAKS_BINARY, "Pinned BioStudies source and native tool required")
class BioStudiesStagedTests(RepositoryCase):
    def test_identical_public_documents_still_block_when_staged(self):
        for path, _, blob in FILES:
            target = self.root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(scanner.git_bytes(Path(SOURCE), "cat-file", "blob", blob))
            self.git("add", "--", path)
        code, result = scanner.scan(self.root, staged=True, binary=GITLEAKS_BINARY)
        self.assertEqual((code, result["detected_finding_count"],
                          result["reviewed_nonsecret_count"], result["finding_count"]),
                         (1, 2, 0, 2))
