"""Synthetic bundle controls; fixture bytes are not native document evidence."""

import copy
import hashlib
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

import verify_typesetting_receipt as verifier
from verify_receipt import ReceiptError


REPOSITORY, REVISION, TREE = "owner/thesis", "a" * 40, "b" * 40
NOW = datetime(2026, 12, 17, 10, tzinfo=UTC)
CUTOFF = datetime(2026, 12, 15, tzinfo=UTC)
DEADLINE = datetime(2026, 12, 22, tzinfo=UTC)
GENERATED, STARTED, FINISHED = ("2026-12-16T11:00:00Z", "2026-12-16T10:00:00Z",
                                "2026-12-16T10:01:00Z")
IDS = ["CON-03", "EVD-01"]
BASE = ["source-and-artifact-integrity", "native-verification", "property-revision-binding"]


def encoded(value):
    return json.dumps(value, sort_keys=True).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class TypesettingReceiptTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.bundle = self.root / "bundle"
        self.bundle.mkdir()
        self.native = {"schema_version": 1, "source_revision": REVISION,
                       "source_dirty": False, "passed": True,
                       "started_at_utc": STARTED, "finished_at_utc": FINISHED}
        self.properties = {"schema_version": 1, "passed": True, "seed": 42}
        self.payload = {"artifacts/document.pdf": b"synthetic non-rendered bytes",
                        "artifacts/empty.log": b""}
        identity = {"repository": REPOSITORY, "revision": REVISION, "tree": TREE}
        self.sidecar = {
            "schema_version": 1, "artifact_kind": "umthesis-requirement-evidence",
            "privacy": "internal-not-reviewer-safe", "source": {**identity, "dirty": False},
            "generated_at": GENERATED, "review_by": DEADLINE.isoformat(),
            "native": {"artifact": "artifacts/native.json", "schema_version": 1,
                       "passed": True, "started_at": STARTED, "finished_at": FINISHED},
            "properties": {"artifact": "artifacts/properties.json", "passed": True,
                           "seed": 42, "exact_revision_execution": "uncollected-legacy-report"},
            "request": {
                "schema_version": 1, **identity,
                "run": {"not_before": STARTED, "review_by": DEADLINE.isoformat()},
                "native": {"path": "native.json", "schema_version": 1},
                "properties": {"path": "properties.json", "schema_version": 1}, "sidecars": [],
            },
            "requirements": [
                {"id": key, "result": outcome, "programme_required": True,
                 "expected": "executed-pass", "full_requirement_qualified": False}
                for key, outcome in zip(IDS, ("blocked", "unexecuted"))
            ],
            "sidecars": [], "overall_result": "partial",
            "full_programme_qualified": False, "institutional_approval": False, "blind_safe": False,
        }
        self.wrapper = {
            "schema_version": 1, "repository": REPOSITORY, "revision": REVISION,
            "generated_at": GENERATED, "result": "partial", "seed": 42,
            "checks": [{"name": BASE[0], "result": "pass"},
                       {"name": BASE[1], "result": "pass", "evidence": "artifacts/native.json"},
                       {"name": BASE[2], "result": "skip", "evidence": "artifacts/properties.json"},
                       *[{"name": key, "result": "skip", "evidence": "requirement-status.json"}
                         for key in IDS]],
        }
        self.write_bundle()

    def write_bundle(self):
        payload = {**self.payload, "artifacts/native.json": encoded(self.native),
                   "artifacts/properties.json": encoded(self.properties)}
        for name, raw in payload.items():
            path = self.bundle / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        for key in ("native", "properties"):
            self.sidecar["request"][key]["sha256"] = digest(payload[self.sidecar[key]["artifact"]])
        self.sidecar["artifacts"] = [
            {"path": name, "sha256": digest(raw), "bytes": len(raw)}
            for name, raw in payload.items()
        ]
        raw = encoded(self.sidecar)
        (self.bundle / "requirement-status.json").write_bytes(raw)
        self.wrapper["artifacts"] = [{"path": name, "sha256": digest(value)}
                                    for name, value in {**payload, "requirement-status.json": raw}.items()]
        self.write_wrapper()

    def write_wrapper(self):
        raw = encoded(self.wrapper)
        (self.bundle / "verification-receipt.json").write_bytes(raw)
        self.expected_digest = digest(raw)

    def rewrite_sidecar(self, raw):
        (self.bundle / "requirement-status.json").write_bytes(raw)
        for item in self.wrapper["artifacts"]:
            if item["path"] == "requirement-status.json":
                item["sha256"] = digest(raw)
        self.write_wrapper()

    def inspect(self, **changes):
        kwargs = dict(expected_digest=self.expected_digest, repository=REPOSITORY,
                      revision=REVISION, tree=TREE, required_checks=BASE + IDS,
                      expected_requirements=IDS, not_before=CUTOFF,
                      review_by=DEADLINE, now=NOW)
        kwargs.update(changes)
        return verifier.inspect_typesetting_bundle(self.bundle, **kwargs)

    def test_linked_bytes_preserve_partial_without_new_authority(self):
        result = self.inspect()
        self.assertEqual(result["result"], "partial")
        self.assertEqual(result["artifact_count"], 5)
        self.assertEqual(result["requirement_results"], {"blocked": 1, "unexecuted": 1})
        self.assertTrue(result["native_passed"])
        self.assertTrue(result["artifact_digests_verified"])
        for field in ("provenance_verified", "source_checkout_verified",
                      "full_programme_qualified", "institutional_approval",
                      "reviewer_safe", "write_authorized"):
            self.assertFalse(result[field])
        self.assertEqual(result["property_revision_binding"], "uncollected")
        self.assertNotIn("synthetic non-rendered", json.dumps(result))

    def test_failed_native_and_requirement_results_remain_failed(self):
        self.native["passed"] = self.sidecar["native"]["passed"] = False
        self.wrapper["checks"][1]["result"] = "fail"
        self.sidecar["requirements"][0]["result"] = "executed-fail"
        self.wrapper["checks"][3]["result"] = "fail"
        self.sidecar["overall_result"] = self.wrapper["result"] = "fail"
        self.write_bundle()
        result = self.inspect()
        self.assertEqual(result["result"], "fail")
        self.assertFalse(result["native_passed"])

    def test_bounded_pass_observation_cannot_qualify_a_whole_requirement(self):
        self.sidecar["requirements"][0]["result"] = "executed-pass"
        self.write_bundle()
        self.assertEqual(self.inspect()["result"], "partial")
        self.sidecar["requirements"][0]["full_requirement_qualified"] = True
        self.write_bundle()
        with self.assertRaises(ReceiptError):
            self.inspect()

    def test_required_uninterpreted_sidecars_stay_unsupported(self):
        raw = encoded({"passed": True, "institutional_approval": True})
        self.payload["artifacts/policy.json"] = raw
        self.sidecar["sidecars"] = [{"id": "policy", "role": "policy", "schema_version": "1",
                                   "required": True, "artifact": "artifacts/policy.json",
                                   "status": "unsupported"}]
        self.sidecar["request"]["sidecars"] = [{
            "id": "policy", "role": "policy", "schema_version": "1", "required": True,
            "path": "policy.json", "sha256": digest(raw),
        }]
        self.write_bundle()
        result = self.inspect()
        self.assertEqual(result["unsupported_sidecar_count"], 1)
        self.assertEqual(result["required_unsupported_sidecar_count"], 1)
        self.assertEqual(result["result"], "partial")
        self.assertFalse(result["institutional_approval"])
        self.sidecar["sidecars"][0]["status"] = "pass"
        self.write_bundle()
        with self.assertRaises(ReceiptError):
            self.inspect()

    def test_original_digests_detect_wrapper_and_artifact_substitution(self):
        original = self.expected_digest
        self.wrapper["seed"] = 100
        self.write_wrapper()
        with self.assertRaisesRegex(ReceiptError, "digest_mismatch"):
            self.inspect(expected_digest=original)
        self.wrapper["seed"] = 42
        self.write_bundle()
        (self.bundle / "artifacts/document.pdf").write_bytes(b"changed")
        with self.assertRaisesRegex(ReceiptError, "artifact_digest_mismatch"):
            self.inspect()

    def test_missing_and_unbound_artifacts_fail(self):
        (self.bundle / "artifacts/document.pdf").unlink()
        with self.assertRaises(ReceiptError):
            self.inspect()
        self.write_bundle()
        self.wrapper["checks"][3]["evidence"] = "undeclared.json"
        self.write_wrapper()
        with self.assertRaisesRegex(ReceiptError, "unbound_check_evidence"):
            self.inspect()

    def test_unsafe_and_noncanonical_artifact_paths_fail(self):
        original = copy.deepcopy(self.wrapper)
        for name in ("../private", "/tmp/private", "./artifacts/native.json",
                     "artifacts//native.json", "artifacts/../native.json",
                     "artifacts\\native.json", "C:/private", "artifact\n.json"):
            with self.subTest(name=name):
                self.wrapper = copy.deepcopy(original)
                self.wrapper["artifacts"][0]["path"] = name
                self.write_wrapper()
                with self.assertRaises(ReceiptError):
                    self.inspect()

    def test_duplicate_and_self_referential_artifacts_fail(self):
        self.wrapper["artifacts"].append(copy.deepcopy(self.wrapper["artifacts"][0]))
        self.write_wrapper()
        with self.assertRaisesRegex(ReceiptError, "invalid_artifact_inventory"):
            self.inspect()
        self.write_bundle()
        self.wrapper["artifacts"][0]["path"] = "verification-receipt.json"
        self.write_wrapper()
        with self.assertRaisesRegex(ReceiptError, "invalid_artifact_inventory"):
            self.inspect()

    @unittest.skipUnless(hasattr(os, "symlink"), "Requires filesystem links")
    def test_root_directory_and_file_symlinks_fail(self):
        alias = self.root / "alias"
        alias.symlink_to(self.bundle, target_is_directory=True)
        with self.assertRaises(ReceiptError):
            verifier.inspect_typesetting_bundle(alias, expected_digest=self.expected_digest,
                repository=REPOSITORY, revision=REVISION, tree=TREE,
                required_checks=BASE + IDS, expected_requirements=IDS,
                not_before=CUTOFF, review_by=DEADLINE, now=NOW)
        target = self.bundle / "artifacts/document.pdf"
        raw = target.read_bytes()
        target.unlink()
        outside = self.root / "outside.pdf"
        outside.write_bytes(raw)
        target.symlink_to(outside)
        with self.assertRaises(ReceiptError):
            self.inspect()
        target.unlink()
        target.write_bytes(raw)
        originals = self.bundle / "artifacts"
        moved = self.root / "moved-artifacts"
        originals.rename(moved)
        originals.symlink_to(moved, target_is_directory=True)
        with self.assertRaises(ReceiptError):
            self.inspect()

    @unittest.skipUnless(hasattr(os, "link"), "Requires hard links")
    def test_hardlink_alias_is_not_an_independent_artifact(self):
        target = self.bundle / "artifacts/document.pdf"
        outside = self.root / "outside.pdf"
        outside.write_bytes(target.read_bytes())
        target.unlink()
        os.link(outside, target)
        with self.assertRaises(ReceiptError):
            self.inspect()

    @unittest.skipUnless(hasattr(os, "mkfifo"), "Requires POSIX FIFO")
    def test_nonregular_artifact_is_rejected_without_blocking(self):
        target = self.bundle / "artifacts/document.pdf"
        target.unlink()
        os.mkfifo(target)
        with self.assertRaises(ReceiptError):
            self.inspect()

    def test_expected_sidecar_and_native_source_identities_must_agree(self):
        original = copy.deepcopy(self.sidecar)
        for area, key, value in (("source", "tree", "c" * 40),
                                 ("source", "revision", "c" * 40),
                                 ("source", "repository", "owner/other"),
                                 ("source", "dirty", True),
                                 ("request", "tree", "c" * 40)):
            with self.subTest(area=area, key=key):
                self.sidecar = copy.deepcopy(original)
                self.sidecar[area][key] = value
                self.write_bundle()
                with self.assertRaises(ReceiptError):
                    self.inspect()
        self.sidecar = original
        self.native["source_revision"] = "c" * 40
        self.write_bundle()
        with self.assertRaises(ReceiptError):
            self.inspect()

    def test_missing_extra_or_duplicate_requirement_inventories_fail(self):
        original = copy.deepcopy(self.sidecar["requirements"])
        for candidate in (original[:-1], original + [original[0]],
                          original + [{**original[0], "id": "SCI-01"}]):
            with self.subTest(count=len(candidate)):
                self.sidecar["requirements"] = candidate
                self.write_bundle()
                with self.assertRaises(ReceiptError):
                    self.inspect()
        self.sidecar["requirements"] = original
        self.write_bundle()
        for ids in ([], ["CON-03", "CON-03"], ["CON-03", "not-an-id"]):
            with self.subTest(ids=ids), self.assertRaises(ReceiptError):
                self.inspect(expected_requirements=ids)
        with self.assertRaises(ReceiptError):
            self.inspect(required_checks=BASE)

    def test_metadata_cannot_contradict_bound_payloads_or_native_requests(self):
        self.native["passed"] = False
        self.write_bundle()
        with self.assertRaises(ReceiptError):
            self.inspect()
        self.native["passed"] = True
        self.properties["seed"] = 43
        self.write_bundle()
        with self.assertRaises(ReceiptError):
            self.inspect()
        self.properties["seed"] = 42
        self.sidecar["request"]["native"]["path"] = "properties.json"
        self.write_bundle()
        with self.assertRaises(ReceiptError):
            self.inspect()

    def test_internal_bundle_cannot_grant_approval_or_publication(self):
        for key in ("institutional_approval", "blind_safe", "full_programme_qualified"):
            with self.subTest(key=key):
                self.sidecar[key] = True
                self.write_bundle()
                with self.assertRaises(ReceiptError):
                    self.inspect()
                self.sidecar[key] = False
        self.sidecar["schema_version"] = True
        self.write_bundle()
        with self.assertRaises(ReceiptError):
            self.inspect()

    def test_freshness_is_independent_and_covers_native_execution(self):
        with self.assertRaises(ReceiptError):
            self.inspect(now=datetime(2026, 12, 23, tzinfo=UTC))
        with self.assertRaises(ReceiptError):
            self.inspect(review_by=datetime(2026, 12, 24, tzinfo=UTC))
        self.native["started_at_utc"] = "2026-12-14T10:00:00Z"
        self.sidecar["native"]["started_at"] = self.native["started_at_utc"]
        self.write_bundle()
        with self.assertRaises(ReceiptError):
            self.inspect()
        self.native["started_at_utc"] = self.sidecar["native"]["started_at"] = STARTED
        self.sidecar["generated_at"] = "2026-12-16T10:59:59Z"
        self.write_bundle()
        with self.assertRaises(ReceiptError):
            self.inspect()

    def test_strict_json_rejects_ambiguous_bound_sidecars(self):
        raw = (self.bundle / "requirement-status.json").read_bytes()
        variants = (
            raw.replace(b'"schema_version": 1', b'"schema_version": 1, "schema_version": 1', 1),
            raw.replace(b'"overall_result": "partial"', b'"overall_result": NaN'),
            b"[]", b"\xff",
        )
        for changed in variants:
            with self.subTest(value=changed[:30]):
                self.rewrite_sidecar(changed)
                with self.assertRaises(ReceiptError):
                    self.inspect()

    def test_count_file_and_total_byte_limits_are_enforced(self):
        for constant, value in (("MAX_ARTIFACTS", 2), ("MAX_ARTIFACT_BYTES", 8),
                                ("MAX_BUNDLE_BYTES", 8)):
            with self.subTest(constant=constant), patch.object(verifier, constant, value):
                with self.assertRaises(ReceiptError):
                    self.inspect()

    def test_cli_nonpass_and_invalid_output_do_not_echo_private_content(self):
        args = [str(self.bundle), "--sha256", self.expected_digest,
                "--repository", REPOSITORY, "--revision", REVISION, "--tree", TREE,
                "--not-before", CUTOFF.isoformat(), "--review-by", DEADLINE.isoformat()]
        for key in BASE + IDS:
            args.extend(["--require-check", key])
        for key in IDS:
            args.extend(["--requirement-id", key])
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(verifier.main(args, now=NOW), 1)
        self.assertEqual(json.loads(output.getvalue())["result"], "partial")
        (self.bundle / "artifacts/document.pdf").write_bytes(b"PRIVATE_SENTINEL")
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(verifier.main(args, now=NOW), 2)
        self.assertNotIn("PRIVATE_SENTINEL", output.getvalue())
        self.assertNotIn(str(self.bundle), output.getvalue())
        self.assertFalse(json.loads(output.getvalue())["write_authorized"])


if __name__ == "__main__":
    unittest.main()

