"""Exact public numerical spans and a synthetic tenant UUID retain normal gates."""

from __future__ import annotations

import hashlib
import json
import unittest
import uuid
from collections import Counter
from unittest.mock import patch

import privacy_scan
import secrets_scan
import test_privacy_scan as privacy_fixtures
import test_secrets_scan as secret_fixtures


PREFIX = "providers/mchs/"
PATH = PREFIX + "tests/data/subacute_expected.csv"
TENANT_PATH = PREFIX + "power-platform/evidence/powerapp-runtime-launch-20260525.json"
IMPORT_COMMIT = "2e0f12baff6dbac73ac4bb53b84fb68fdaadb47c"
IDENTITY_INVENTORY_SHA256 = (
    "b2d0892ec7da89e90ad7b9b1f7ee71939e6c82e5e443bba789fdacce70c67fd7"
)
TENANT_VALUE_SHA256 = (
    "a4ad8c43400a84d2503e3f7dab2b5a0ee6c4a22f5e5625ba892bc16122be47ab"
)
COUNTS = {
    "excel_calculator/data/2025/weights.csv": 3,
    "excel_calculator/data/weights.csv": 3,
    "tests/data/2019/nep19_aa_price_weights.csv": 1,
    "tests/data/2026/drg12_masterlist.csv": 15,
    "tests/data/2026/nep26_aa_price_weights.csv": 2,
    "tests/data/2026/nep26_sa_snap_price_weights.csv": 1,
    "tests/data/drg11_masterlist.csv": 26,
    "tests/data/nep25_aa_price_weights.csv": 1,
    "tests/data/nep25_sa_snap_price_weights.csv": 1,
    "tests/data/subacute_expected.csv": 1,
}


class DapanePublishedReviewTests(unittest.TestCase):
    def test_only_the_54_independently_reconciled_numeric_spans_are_registered(self):
        reviewed = sorted(
            item for item in privacy_scan.load_privacy_reviews()
            if item[1].startswith(PREFIX)
        )
        self.assertEqual(len(reviewed), 54)
        self.assertEqual(Counter(item[1] for item in reviewed),
                         Counter({PREFIX + key: value for key, value in COUNTS.items()}))
        self.assertEqual({item[2] for item in reviewed}, {"PHONE_NUMBER"})
        self.assertEqual({item[7] for item in reviewed}, {"repository"})
        encoded = json.dumps(reviewed, separators=(",", ":")).encode()
        self.assertEqual(hashlib.sha256(encoded).hexdigest(), IDENTITY_INVENTORY_SHA256)

    def test_the_synthetic_tenant_admission_binds_only_its_importing_commit(self):
        expected = {(IMPORT_COMMIT, TENANT_PATH, "generic-api-key", 24,
                     TENANT_VALUE_SHA256)}
        actual = {item for item in secrets_scan.load_reviewed_findings()
                  if item[1].startswith(PREFIX)}
        self.assertEqual(actual, expected)


@unittest.skipUnless(privacy_fixtures.HAS_PRESIDIO, "Presidio runtime unavailable")
class DapaneNumericReviewBehaviorTests(privacy_fixtures.GitFixture):
    def setUp(self):
        super().setUp()
        # Zero-input numerical detector fixture derived from an ACMA reserved
        # fictional number, not copied patient, account or source-table data.
        self.numeric = "0." + "491" + "570" + "006"
        self.contact = "+61 " + "491 " + "570 " + "007"
        self.text = "NWAU25,contact_phone\n" + self.numeric + "," + self.contact + "\n"
        self.put(PATH, self.text)
        self.commit()
        self.blob = self.git("rev-parse", "HEAD:" + PATH)
        self.recognizer = next(item for item in privacy_scan.build_recognizers()
                               if "PHONE_NUMBER" in item.supported_entities)
        matches = [item for item in self.recognizer.analyze(
            text=self.text, entities=self.recognizer.supported_entities, nlp_artifacts=None
        ) if item.score > 0]
        self.assertEqual(len(matches), 2)
        numeric = next(item for item in matches
                       if self.text[item.start:item.end] == self.numeric)
        self.entry = {
            "blob": self.blob, "path": PATH, "entity": "PHONE_NUMBER", "line": 2,
            "start": numeric.start, "end": numeric.end,
            "value_sha256": hashlib.sha256(self.numeric.encode()).hexdigest(),
            "profile": "repository",
            "reason": "Generated numeric cell in a disposable regression fixture, not a contact field.",
            "evidence_urls": ["https://github.com/example/project/commit/" + self.blob],
        }
        self.registry = self.root / "trusted-review.json"
        self.write_review()

    def write_review(self, **overrides):
        self.registry.write_text(json.dumps({
            "schema_version": 1, "findings": [{**self.entry, **overrides}],
        }))

    def scan(self, **kwargs):
        with patch.object(privacy_scan, "TRUSTED_PRIVACY_REVIEWS", self.registry):
            return privacy_scan.scan_repository(self.root, recognizers=[self.recognizer],
                                                **kwargs)

    def test_real_registry_does_not_admit_different_bytes_at_the_reviewed_path(self):
        report = privacy_scan.scan_repository(self.root, recognizers=[self.recognizer])
        self.assertEqual((report["reviewed_nonidentifier_count"],
                          report["blocking_findings"]), (0, 2))

    def test_numeric_admission_keeps_neighboring_contact_blocking_and_value_free(self):
        report = self.scan()
        self.assertEqual((report["reviewed_nonidentifier_count"],
                          report["blocking_findings"]), (1, 1))
        for value in (self.numeric, self.contact):
            self.assertNotIn(value, json.dumps(report))

    def test_identical_digits_in_an_unreviewed_contact_cell_still_block(self):
        self.put(PATH, self.text.replace(self.contact, self.numeric))
        self.commit()
        self.write_review(blob=self.git("rev-parse", "HEAD:" + PATH))
        report = self.scan()
        self.assertEqual((report["reviewed_nonidentifier_count"],
                          report["blocking_findings"]), (1, 1))

    def test_changed_columns_and_new_phone_revoke_the_whole_blob_admission(self):
        variants = {
            "contact_column": self.text.replace("NWAU25", "mobile"),
            "numeric_header_change": self.text.replace("NWAU25", "NWAU26"),
            "extra_phone": self.text + "0,+61 " + "491 " + "570 " + "008\n",
        }
        for name, text in variants.items():
            with self.subTest(name=name):
                self.put(PATH, text)
                self.commit()
                report = self.scan()
                self.assertEqual(report["reviewed_nonidentifier_count"], 0)
                self.assertEqual(report["blocking_findings"],
                                 3 if name == "extra_phone" else 2)

    def test_identical_bytes_at_an_unreviewed_path_still_block(self):
        other = PREFIX + "tests/data/contacts.csv"
        self.put(other, self.text)
        self.git("rm", "--", PATH)
        self.commit()
        report = self.scan()
        self.assertEqual((report["reviewed_nonidentifier_count"],
                          report["blocking_findings"]), (0, 2))

    def test_sensitive_and_staged_scopes_do_not_apply_the_exact_review(self):
        sensitive = self.scan(profile="sensitive")
        self.assertEqual((sensitive["reviewed_nonidentifier_count"],
                          sensitive["blocking_findings"]), (0, 2))
        self.put(PATH, self.text + "\n")
        self.write_review(blob=self.git("rev-parse", ":" + PATH))
        staged = self.scan(staged=True)
        self.assertEqual((staged["reviewed_nonidentifier_count"],
                          staged["blocking_findings"]), (0, 2))


@unittest.skipUnless(secret_fixtures.GITLEAKS_BINARY, "Verified Gitleaks binary unavailable")
class DapaneSyntheticTenantBehaviorTests(secret_fixtures.RepositoryCase):
    def test_exact_tenant_review_preserves_changed_identity_and_neighbor_gates(self):
        tenant = str(uuid.uuid5(uuid.NAMESPACE_URL, "https://example.invalid/tenant-fixture"))
        document = {"observedRuntimeState": {"authenticationTenant": tenant}}
        path = self.root / TENANT_PATH
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(document, indent=2) + "\n")
        self.git("add", "--", TENANT_PATH)
        self.git("commit", "-qm", "Synthetic tenant fixture")
        commit = self.git("rev-parse", "HEAD")
        baseline_code, baseline = self.scan(binary=secret_fixtures.GITLEAKS_BINARY,
                                            base=self.base)
        self.assertEqual((baseline_code, baseline["finding_count"]), (1, 1))
        finding = baseline["findings"][0]
        self.assertEqual(finding["rule_id"], "generic-api-key")
        entry = {
            "commit": commit, "path": TENANT_PATH, "rule_id": finding["rule_id"],
            "line": finding["line"], "value_sha256": hashlib.sha256(tenant.encode()).hexdigest(),
            "reason": "Generated synthetic tenant UUID in a disposable exact-admission fixture.",
            "evidence_urls": ["https://github.com/example/project/commit/" + commit],
        }
        registry = self.directory / "trusted-review.json"

        def scan(overrides=None):
            registry.write_text(json.dumps({
                "schema_version": 1, "findings": [{**entry, **(overrides or {})}],
            }))
            with patch.object(secrets_scan, "TRUSTED_REVIEWED_FINDINGS", registry):
                return self.scan(binary=secret_fixtures.GITLEAKS_BINARY, base=self.base)

        code, summary = scan()
        self.assertEqual((code, summary["reviewed_nonsecret_count"],
                          summary["finding_count"]), (0, 1, 0))
        self.assertNotIn(tenant, json.dumps(summary))
        for field, value in (("commit", "1" * 40), ("path", "data/other.json"),
                             ("rule_id", "github-pat"), ("line", entry["line"] + 1),
                             ("value_sha256", "0" * 64)):
            with self.subTest(field=field):
                code, summary = scan({field: value})
                self.assertEqual((code, summary["reviewed_nonsecret_count"],
                                  summary["finding_count"]), (1, 0, 1))
        generated_key = hashlib.sha256(b"fictional-neighbor-for-dapane-test").hexdigest()
        document["api_key"] = generated_key
        path.write_text(json.dumps(document, indent=2) + "\n")
        self.git("add", "--", TENANT_PATH)
        self.git("commit", "-qm", "Unreviewed synthetic neighboring key")
        code, summary = scan()
        self.assertEqual((code, summary["reviewed_nonsecret_count"],
                          summary["finding_count"]), (1, 1, 1))
        self.assertNotIn(generated_key, json.dumps(summary))
