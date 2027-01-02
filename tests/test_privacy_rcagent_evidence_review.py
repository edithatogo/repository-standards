"""Exact rcagent geometry/digest reviews; native controls never disclose matches."""

from __future__ import annotations

from collections import Counter
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch
from xml.parsers import expat

import privacy_scan
import secrets_scan


ROOT = Path(__file__).resolve().parents[1]
RECORD_PATH = "privacy/rcagent-397-evidence-review-20270103.json"
RECORD = json.loads((ROOT / RECORD_PATH).read_bytes())
PREFIX = "conductor/tracks/investigation-representations_20261130/pedigree-maturity-20270102/experiments/"
SVG_PATH = PREFIX + "evidence/scalability-v1/figure.svg"
PRESIDIO_FIELDS = ("blob", "path", "entity", "line", "start", "end", "value_sha256", "profile")
GITLEAKS_FIELDS = ("commit", "path", "rule_id", "line", "value_sha256")
SOURCE_ENV = os.environ.get("RCAGENT_EVIDENCE_REVIEW_SOURCE", "")
SOURCE_ROOT = Path(SOURCE_ENV) if SOURCE_ENV else None
GITLEAKS_BINARY = os.environ.get("GITLEAKS_BINARY", "")
NATIVE_AVAILABLE = bool(
    SOURCE_ROOT and SOURCE_ROOT.is_dir()
    and importlib.util.find_spec("presidio_analyzer")
    and GITLEAKS_BINARY and os.access(GITLEAKS_BINARY, os.X_OK)
)
INVENTORY_SHA256 = "f6bd3aa8da243d9e73c641b359ef7457164e405e35fb917b64302aece3dbbedc"


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def identity(row, fields):
    return tuple(row[field] for field in fields)


def registry(path):
    raw = path.read_bytes()
    return raw, json.loads(raw)["findings"]


def gitleaks_review_rows():
    """Read only the existing loader's validated hash/metadata review schema."""
    registered = secrets_scan.load_reviewed_findings()
    _, rows = registry(secrets_scan.TRUSTED_REVIEWED_FINDINGS)
    fields = (*GITLEAKS_FIELDS, "reason", "evidence_urls")
    if any(set(row) != set(fields) for row in rows):
        raise AssertionError("Gitleaks review metadata schema changed")
    if {identity(row, GITLEAKS_FIELDS) for row in rows} != registered:
        raise AssertionError("Gitleaks review identities differ from the validated loader")
    return [{field: row[field] for field in fields} for row in rows]


def svg_definition_paths(text):
    """Read namespace-aware SVG metadata without resolving DTDs or entities."""
    parser = expat.ParserCreate(namespace_separator="}")
    if not parser.SetParamEntityParsing(expat.XML_PARAM_ENTITY_PARSING_NEVER):
        raise ValueError("XML parameter entity parsing could not be disabled")
    parser.UseForeignDTD(False)

    def reject_definition(*_args):
        raise ValueError("XML entity declarations and internal DTD subsets are disabled")

    def doctype(_name, _system_id, _public_id, internal_subset):
        if internal_subset:
            reject_definition()

    parser.StartDoctypeDeclHandler = doctype
    parser.EntityDeclHandler = reject_definition
    parser.UnparsedEntityDeclHandler = reject_definition
    parser.ExternalEntityRefHandler = reject_definition
    ancestors = []
    paths = {}
    namespace = "http://www.w3.org/2000/svg}"

    def start(name, attributes):
        if name == namespace + "path" and namespace + "defs" in ancestors:
            paths[attributes.get("id")] = dict(attributes)
        ancestors.append(name)

    def end(_name):
        ancestors.pop()

    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.Parse(text, True)
    return paths


def prior_registry_bytes(raw, count):
    """Remove only appended objects, preserving heterogeneous original JSON."""
    text = raw.decode()
    cursor = text.index("[", text.index('"findings"')) + 1
    decoder = json.JSONDecoder()
    ends = []
    while True:
        while text[cursor].isspace():
            cursor += 1
        if text[cursor] == "]":
            break
        _, cursor = decoder.raw_decode(text, cursor)
        ends.append(cursor)
        while text[cursor].isspace():
            cursor += 1
        if text[cursor] == ",":
            cursor += 1
    return (text[:ends[count - 1]] + text[ends[-1]:]).encode()


class RcagentEvidenceRegistryTests(unittest.TestCase):
    def test_all_eighteen_native_svg_identities_are_registered(self):
        expected = {identity(row, PRESIDIO_FIELDS) for row in RECORD["presidio_identities"]}
        actual = {row for row in privacy_scan.load_privacy_reviews() if row[1] == SVG_PATH}
        self.assertEqual(len(expected), 18)
        self.assertEqual(actual, expected)

    def test_both_native_digest_identities_are_registered(self):
        expected = {identity(row, GITLEAKS_FIELDS) for row in RECORD["gitleaks_identities"]}
        paths = {row[1] for row in expected}
        actual = {row for row in secrets_scan.load_reviewed_findings()
                  if row[0] == RECORD["source_commit"] and row[1] in paths}
        self.assertEqual(len(expected), 2)
        self.assertEqual(actual, expected)

    def test_prior_presidio_identities_order_and_other_records_are_preserved(self):
        _, rows = registry(privacy_scan.TRUSTED_PRIVACY_REVIEWS)
        prior = rows[:300]
        fields = {*PRESIDIO_FIELDS, "line_sha256"}
        projection = [{key: value for key, value in row.items() if key in fields} for row in prior]
        expected = RECORD["registry_preservation"]["presidio"]
        self.assertEqual(digest(canonical(projection)), expected["prior_identity_projection_sha256"])
        outside = [row for index, row in enumerate(prior) if index not in range(225, 256)]
        self.assertEqual(len(outside), 269)
        self.assertEqual(digest(canonical(outside)), expected["prior_outside_metadata_records_sha256"])

    def test_prior_presidio_bytes_and_full_metadata_are_recoverable(self):
        raw, rows = registry(privacy_scan.TRUSTED_PRIVACY_REVIEWS)
        lines = raw.decode().splitlines(keepends=True)
        records = lines[3:3 + len(rows)][:300]
        for archive in RECORD["metadata_reference_replacements"]:
            index = archive["index"]
            old = json.loads(archive["original_record_line"].strip().rstrip(","))
            self.assertEqual({key: old[key] for key in archive["identity"]}, archive["identity"])
            for field in ("reason", "evidence_urls"):
                self.assertEqual(old[field], archive["originalMetadata"][field])
            restored = copy.deepcopy(rows[index])
            observed_metadata = {key: restored[key] for key in ("reason", "evidence_urls")}
            self.assertIn(observed_metadata, [archive["originalMetadata"], archive["replacementMetadata"]])
            restored.update(archive["originalMetadata"])
            self.assertEqual(restored, old)
            self.assertEqual(archive["replacementMetadata"]["evidence_urls"], [archive["reference"]])
            self.assertIn("/blob/95f0db51cd7181f958678f0c07c74c4141d675fb/", archive["reference"])
            records[index] = archive["original_record_line"]
        records[-1] = records[-1].rstrip("\n").removesuffix(",") + "\n"
        restored_raw = "".join(lines[:3] + records + lines[3 + len(rows):]).encode()
        self.assertEqual(digest(restored_raw), RECORD["registry_preservation"]["presidio"]["prior_sha256"])

    def test_prior_gitleaks_records_order_and_bytes_are_preserved(self):
        raw, rows = registry(secrets_scan.TRUSTED_REVIEWED_FINDINGS)
        expected = RECORD["registry_preservation"]["gitleaks"]
        self.assertEqual(digest(canonical(rows[:1035])), expected["prior_records_sha256"])
        prior_raw = prior_registry_bytes(raw, 1035)
        self.assertEqual(digest(prior_raw), expected["prior_sha256"])

    def test_existing_fixed_caps_and_strict_loaders_are_preserved(self):
        self.assertEqual(privacy_scan.MAX_PRIVACY_REVIEW_BYTES, 256 * 1024)
        self.assertEqual(secrets_scan.MAX_REVIEW_REGISTRY_BYTES, 768 * 1024)
        for path, limit, loaded in (
            (privacy_scan.TRUSTED_PRIVACY_REVIEWS, 262144, privacy_scan.load_privacy_reviews()),
            (secrets_scan.TRUSTED_REVIEWED_FINDINGS, 786432, secrets_scan.load_reviewed_findings()),
        ):
            raw, rows = registry(path)
            self.assertLessEqual(len(raw), limit)
            self.assertEqual(len(loaded), len(rows))
        self.assertTrue(all("line_sha256" not in row for row in RECORD["presidio_identities"]))

    def test_observed_inventory_and_original_failure_are_bound(self):
        inventory = {"presidio": RECORD["presidio_identities"], "gitleaks": RECORD["gitleaks_identities"]}
        self.assertEqual(digest(canonical(inventory)), INVENTORY_SHA256)
        self.assertEqual(RECORD["inventory_sha256"], INVENTORY_SHA256)
        self.assertEqual(RECORD["source_commit"], "d285ed40730e40e2bca71256a4a3942e5a0da569")
        self.assertEqual(RECORD["source_base"], "b48fdb273946eff06b2c55776648cb849baeefb6")
        self.assertEqual(RECORD["native_observation"]["original_gate_result"], "failure")
        self.assertTrue(RECORD["native_observation"]["observed_and_uninstrumented_public_results_identical"])
        self.assertFalse(RECORD["broader_observer_workflow_gate"]["all_history_findings_adjudicated"])
        self.assertFalse(RECORD["acceptance"]["coverage_complete"])
        self.assertFalse(RECORD["acceptance"]["scientific_or_clinical_acceptance"])

    def test_scanner_rules_merge_copy_registry_and_limits_are_unchanged(self):
        for path, expected in RECORD["unchanged_controls"].items():
            with self.subTest(path=path):
                self.assertEqual("sha256:" + digest((ROOT / path).read_bytes()), expected)


@unittest.skipUnless(NATIVE_AVAILABLE, "Exact immutable rcagent source and installed native scanners are required")
class RcagentEvidenceNativeTests(unittest.TestCase):
    """Required hosted canary: actual source/scanners, no fake recognizers.

    Negative controls use temporary trusted-registry fixtures containing the
    observed exact tuples. Separate positive tests require the installed
    candidate registries to contain those tuples. Source objects stay read-only.
    """

    observations = []

    @classmethod
    def setUpClass(cls):
        cls.observations = []
        cls.root = SOURCE_ROOT.resolve(strict=True)
        cls.recognizers = privacy_scan.build_recognizers()
        cls.svg_raw = privacy_scan.git(cls.root, "cat-file", "blob", RECORD["source_commit"] + ":" + SVG_PATH)
        cls.svg = cls.svg_raw.decode("utf-8")
        cls.svg_blob = RECORD["source_files"][SVG_PATH]["blob"]
        cls.reviews = privacy_scan.load_privacy_reviews()
        cls.expected_privacy = {identity(row, PRESIDIO_FIELDS) for row in RECORD["presidio_identities"]}
        cls.expected_gitleaks_identities = {identity(row, GITLEAKS_FIELDS) for row in RECORD["gitleaks_identities"]}
        cls.gitleaks_review_rows = gitleaks_review_rows()

    def privacy_observation(self, case, reviews, *, text=None, blob=None, profile="repository", staged=False):
        rows = privacy_scan.analyze_text(
            self.svg if text is None else text, SVG_PATH, self.recognizers, profile,
            blob_oid=None if staged else (self.svg_blob if blob is None else blob), reviewed=reviews,
        )
        counts = Counter()
        for row in rows:
            counts[row["severity"]] += row["count"]
        result = {key: counts[key] for key in ("blocking", "advisory", "reviewed_nonidentifier")}
        self.observations.append({"case": case, "scanner": "presidio", "counts": result})
        return rows, result

    def gitleaks_observation(self, case, entries):
        with tempfile.TemporaryDirectory(prefix="rcagent-review-registry-") as directory:
            target = Path(directory) / "reviewed-findings.json"
            target.write_bytes(canonical({"schema_version": 1, "findings": entries}))
            with patch.object(secrets_scan, "TRUSTED_REVIEWED_FINDINGS", target):
                code, summary = secrets_scan.scan(
                    self.root, base=RECORD["source_base"], head=RECORD["source_commit"], binary=GITLEAKS_BINARY,
                )
        counts = (code, summary["detected_finding_count"], summary["reviewed_nonsecret_count"], summary["finding_count"])
        self.observations.append({"case": case, "scanner": "gitleaks", "exit_code": code,
                                  "detected": counts[1], "reviewed": counts[2], "blocking": counts[3],
                                  "mode": summary["mode"], "summary_truncated": summary["summary_truncated"]})
        self.assertFalse(summary["summary_truncated"])
        self.assertEqual(summary["mode"], "commit_range")
        return counts

    def test_exact_source_and_nonidentifier_provenance(self):
        self.assertEqual(privacy_scan.git(self.root, "rev-parse", "HEAD").decode().strip(), RECORD["source_commit"])
        self.assertEqual(privacy_scan.git(self.root, "rev-parse", RECORD["source_commit"] + "^").decode().strip(), RECORD["source_base"])
        for path, source in RECORD["source_files"].items():
            raw = privacy_scan.git(self.root, "cat-file", "blob", RECORD["source_commit"] + ":" + path)
            self.assertEqual(privacy_scan.git(self.root, "rev-parse", RECORD["source_commit"] + ":" + path).decode().strip(), source["blob"])
            self.assertEqual(digest(raw), source["sha256"])
            self.assertEqual(len(raw), source["bytes"])
        generator = RECORD["source_proof"]["generator"]
        plot = privacy_scan.git(self.root, "cat-file", "blob", RECORD["source_commit"] + ":" + generator["path"])
        self.assertEqual(digest(plot), generator["sha256"])
        for case, xml in (
            ("internal subset", '<!DOCTYPE svg [<!ELEMENT svg EMPTY>]><svg xmlns="http://www.w3.org/2000/svg"/>'),
            ("entity declaration", '<!DOCTYPE svg [<!ENTITY sample "unit-test">]><svg xmlns="http://www.w3.org/2000/svg"/>'),
            ("malformed document", '<svg xmlns="http://www.w3.org/2000/svg"><defs></svg>'),
        ):
            with self.subTest(xml_input=case), self.assertRaises((ValueError, expat.ExpatError)):
                svg_definition_paths(xml)
        # An external DOCTYPE is present in the immutable Matplotlib SVG.
        # Its identifier remains metadata; the parser never resolves it.
        paths = svg_definition_paths(self.svg)
        for proof in RECORD["source_proof"]["presidio"]:
            row = proof["identity"]
            self.assertEqual(digest(self.svg[row["start"]:row["end"]].encode()), row["value_sha256"])
            self.assertEqual(self.svg[:row["start"]].count("\n") + 1, row["line"])
            element = paths[proof["glyphId"]]
            match = re.search(r'<path\s+id="' + re.escape(proof["glyphId"]) + r'"\s+d="([^"]+)"', self.svg)
            self.assertIsNotNone(match, "Exact glyph path attribute was not found")
            self.assertTrue(match.start(1) <= row["start"] < row["end"] <= match.end(1), "Match leaves the one glyph path")
            self.assertTrue(element["d"] == match.group(1).replace("\n", " "), "Parsed glyph attribute differs from the exact source attribute")
            line_start = self.svg.rfind("\n", 0, row["start"]) + 1
            line_end = self.svg.find("\n", row["end"])
            line = self.svg[line_start:line_end]
            self.assertTrue(re.fullmatch(r"Q(?:\s+-?\d+(?:\.\d+)?){4}\s*", line) is not None,
                            "Native match is not wholly in a four-coordinate quadratic command")
            self.assertFalse(proof["matchedValueDisclosed"])
        freeze_raw = privacy_scan.git(self.root, "cat-file", "blob", RECORD["source_commit"] + ":" + PREFIX + "freeze-e5-content-v2.json")
        freeze = json.loads(freeze_raw)
        answer_raw = privacy_scan.git(self.root, "cat-file", "blob", RECORD["source_commit"] + ":" + PREFIX + "e5/answer-key-v2.json")
        declared = freeze["files"]["e5/answer-key-v2.json"]
        self.assertTrue(digest(answer_raw) == declared, "Frozen content digest did not reproduce")
        self.assertEqual(len(answer_raw), RECORD["native_observation"]["answer_source"]["bytes"])
        pins = json.loads(privacy_scan.git(self.root, "cat-file", "blob", RECORD["source_commit"] + ":" + PREFIX + "sources/pinned-runtimes.json"))
        external = pins["pypedigree"]["source_sha256"]["src/pypedigree/api.py"]
        declared_by_line = {37: declared, 10: external}
        for row in RECORD["gitleaks_identities"]:
            self.assertEqual(digest(declared_by_line[row["line"]].encode()), row["value_sha256"])
        self.assertTrue(RECORD["native_observation"]["answer_digest_reproduced"])
        self.assertTrue(RECORD["native_observation"]["external_api_digest_binding_matches"])

    def test_real_presidio_withheld_partial_and_installed_reviews(self):
        first = identity(RECORD["presidio_identities"][0], PRESIDIO_FIELDS)
        baseline, before = self.privacy_observation("svg_without_new_reviews", self.reviews - self.expected_privacy)
        current, after = self.privacy_observation("svg_installed_registry", self.reviews)
        _, partial = self.privacy_observation("svg_one_actual_span_unreviewed", self.reviews - {first})
        self.assertEqual(before, {"blocking": 18, "advisory": 18, "reviewed_nonidentifier": 0})
        self.assertEqual(after, {"blocking": 0, "advisory": 18, "reviewed_nonidentifier": 18})
        self.assertEqual(partial, {"blocking": 1, "advisory": 18, "reviewed_nonidentifier": 17})
        normalized = [{**row, "severity": "blocking" if row["severity"] == "reviewed_nonidentifier" else row["severity"]} for row in current]
        self.assertEqual(normalized, baseline)

    def test_real_presidio_each_identity_boundary_remains_blocking(self):
        first = identity(RECORD["presidio_identities"][0], PRESIDIO_FIELDS)
        exact = self.reviews | self.expected_privacy
        for position, replacement in ((0, "f" * 40), (1, "other.svg"), (2, "PHONE_NUMBER"),
                                      (3, first[3] + 1), (4, first[4] + 1), (5, first[5] - 1), (6, "0" * 64)):
            changed = list(first)
            changed[position] = replacement
            _, counts = self.privacy_observation("svg_mismatch_" + PRESIDIO_FIELDS[position], (exact - {first}) | {tuple(changed)})
            self.assertEqual(counts, {"blocking": 1, "advisory": 18, "reviewed_nonidentifier": 17})

    def test_real_presidio_changed_bytes_staged_and_sensitive_are_not_admitted(self):
        exact = self.reviews | self.expected_privacy
        changed = self.svg + "\n"
        changed_blob = privacy_scan.git(self.root, "hash-object", "--stdin", input_data=changed.encode()).decode().strip()
        self.assertNotEqual(changed_blob, self.svg_blob)
        _, changed_counts = self.privacy_observation("svg_changed_complete_blob", exact, text=changed, blob=changed_blob)
        _, staged_counts = self.privacy_observation("svg_staged_no_blob_identity", exact, staged=True)
        baseline, sensitive_before = self.privacy_observation("svg_sensitive_without_reviews", set(), profile="sensitive")
        current, sensitive_after = self.privacy_observation("svg_sensitive_with_exact_repository_reviews", exact, profile="sensitive")
        for counts in (changed_counts, staged_counts):
            self.assertEqual(counts, {"blocking": 18, "advisory": 18, "reviewed_nonidentifier": 0})
        self.assertEqual(current, baseline)
        self.assertEqual(sensitive_after, sensitive_before)
        self.assertEqual(sensitive_after["reviewed_nonidentifier"], 0)
        self.assertGreaterEqual(sensitive_after["blocking"], 18)

    def test_real_gitleaks_withheld_partial_and_installed_reviews(self):
        first = identity(RECORD["gitleaks_identities"][0], GITLEAKS_FIELDS)
        baseline = [row for row in self.gitleaks_review_rows if identity(row, GITLEAKS_FIELDS) not in self.expected_gitleaks_identities]
        partial = [row for row in self.gitleaks_review_rows if identity(row, GITLEAKS_FIELDS) != first]
        before = self.gitleaks_observation("range_without_new_reviews", baseline)
        current = self.gitleaks_observation("range_installed_registry", self.gitleaks_review_rows)
        incomplete = self.gitleaks_observation("range_one_original_digest_unreviewed", partial)
        self.assertEqual(before, (1, 2, 0, 2))
        self.assertEqual(current, (0, 2, 2, 0))
        self.assertEqual(incomplete, (1, 2, 1, 1))

    def test_real_gitleaks_each_identity_boundary_remains_blocking(self):
        prior = [row for row in self.gitleaks_review_rows if identity(row, GITLEAKS_FIELDS) not in self.expected_gitleaks_identities]
        controls = [{**row, "reason": "Exact observed source digest in a disposable trusted-registry regression.",
                     "evidence_urls": [RECORD["native_observation"]["url"]]}
                    for row in RECORD["gitleaks_identities"]]
        first = controls[0]
        for field, replacement in (("commit", "f" * 40), ("path", "other.json"), ("rule_id", "github-pat"),
                                    ("line", first["line"] + 1), ("value_sha256", "0" * 64)):
            changed = copy.deepcopy(controls)
            changed[0][field] = replacement
            counts = self.gitleaks_observation("range_mismatch_" + field, prior + changed)
            self.assertEqual(counts, (1, 2, 1, 1))


if __name__ == "__main__":
    unittest.main()
