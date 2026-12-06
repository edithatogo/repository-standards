"""Coverage evidence may authenticate an incomplete observation, not promote it."""

import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

import yaml

import inventory_coverage as coverage
import inventory_coverage_receipt as receipt
from attested_evidence import AttestationError
from test_inventory_interval_history import BOUNDS, observation, failure


ROOT = Path(__file__).resolve().parents[1]
REPO = "example/project"
RID = 7
WID = 8
RUN = 10
ATTEMPT = 2
REV = "a" * 40
ART = 12
ATTEST_ACTION = "actions/attest-build-provenance@4d101475d8b20a2381f78447822ac1eab6504dd8"


def archive(report, name="inventory-coverage.json"):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as z:
        z.writestr(name, json.dumps(report))
    return stream.getvalue()


def provider(raw, *, conclusion="success", change=None, after_change=None):
    run = {"id": RUN, "run_attempt": ATTEMPT, "workflow_id": WID,
           "path": ".github/workflows/inventory-telemetry-coverage.yml",
           "event": "push", "head_branch": "main", "head_sha": REV,
           "repository": {"id": RID, "full_name": REPO},
           "head_repository": {"id": RID}, "status": "completed",
           "conclusion": conclusion, "created_at": "2026-12-06T06:01:00Z",
           "run_started_at": "2026-12-06T06:02:00Z",
           "updated_at": "2026-12-06T06:05:00Z"}
    artifact = {"id": ART, "name": f"inventory-coverage-{RUN}-{ATTEMPT}",
                "expired": False, "size_in_bytes": len(raw),
                "digest": "sha256:" + hashlib.sha256(raw).hexdigest(),
                "created_at": "2026-12-06T06:03:00Z",
                "workflow_run": {"id": RUN, "repository_id": RID,
                                 "head_repository_id": RID, "head_branch": "main",
                                 "head_sha": REV}}
    if change:
        change(run, artifact)
    calls = []
    prefix = f"repos/{REPO}/actions"
    def get(path, query):
        calls.append(path)
        if path == f"{prefix}/runs/{RUN}":
            result = dict(run)
            if after_change and calls.count(path) > 1:
                after_change(result)
            return result
        if path == f"{prefix}/runs/{RUN}/artifacts":
            return {"total_count": 1, "artifacts": [artifact]}
        if path == f"{prefix}/artifacts/{ART}":
            return dict(artifact)
        if path.startswith(f"repos/{REPO}/contents/"):
            name = path.split("/contents/", 1)[1]
            return {"type": "file", "path": name, "sha": receipt.PRODUCER_PINS[name]}
        raise AssertionError(path)
    def download(path, limit):
        calls.append(path)
        if path != f"{prefix}/artifacts/{ART}/zip" or len(raw) > limit:
            raise AssertionError("unexpected download")
        return raw
    def verify(value, **ctx):
        calls.append("verify")
        if ctx["expected_run_attempt"] != ATTEMPT:
            raise AttestationError("attestation_run_mismatch")
        if value != raw:
            raise AttestationError("attestation_unverified")
        if ctx["expected_digest"] != hashlib.sha256(value).hexdigest():
            raise AssertionError("digest mismatch")
        return {"artifact_sha256": ctx["expected_digest"],
                "producer_attestation_verified": True, "producer_run_verified": True}
    return get, download, verify, calls


def inspect(raw, **kwargs):
    get, download, verify, calls = provider(raw, **kwargs)
    result, member = receipt.verify_coverage_run(
        get, download, verify=verify, repository=REPO, repository_id=RID,
        workflow_id=WID, run_id=RUN, expected_run_attempt=ATTEMPT,
        expected_digest=hashlib.sha256(raw).hexdigest())
    return result, member, calls


class CoverageReceiptTests(unittest.TestCase):
    def test_success_is_bound_to_run_and_exact_archive(self):
        raw = archive(observation(0))
        result, (member, digest), calls = inspect(raw)
        self.assertTrue(result["producer_attestation_verified"])
        self.assertTrue(result["producer_run_verified"])
        self.assertTrue(result["artifact_metadata_complete"])
        self.assertEqual(result["interval_status"], "observed")
        self.assertEqual(digest, hashlib.sha256(member).hexdigest())
        self.assertEqual(json.loads(member), observation(0))
        self.assertFalse(result["durable_storage_verified"])
        self.assertFalse(result["write_authorized"])
        self.assertEqual(calls.count("verify"), 4)

    def test_signed_failure_is_not_successful_collection(self):
        result, _, _ = inspect(archive(failure(0)), conclusion="failure")
        self.assertTrue(result["producer_run_verified"])
        self.assertEqual(result["interval_status"], "incomplete")
        self.assertFalse(result["artifact_metadata_complete"])
        self.assertFalse(result["write_authorized"])
        with self.assertRaises(receipt.CoverageReceiptError):
            inspect(archive(failure(0)), conclusion="success")

    def test_incomplete_artifact_listing_cannot_be_promoted(self):
        data = observation(0, state="artifact_unavailable")
        result, _, _ = inspect(archive(data), conclusion="failure")
        self.assertEqual(result["interval_status"], "incomplete")
        self.assertFalse(result["artifact_metadata_complete"])

    def test_untrusted_producer_or_artifact_metadata_rejected(self):
        for change in (lambda r, a: r.update(workflow_id=9),
                       lambda r, a: r.update(head_branch="topic"),
                       lambda r, a: r.update(status="in_progress"),
                       lambda r, a: r.update(conclusion="cancelled"),
                       lambda r, a: a.update(expired=True),
                       lambda r, a: a.update(name="other"),
                       lambda r, a: a.update(digest="sha256:" + "0" * 64),
                       lambda r, a: a["workflow_run"].update(id=99)):
            with self.subTest(change=change), self.assertRaises(receipt.CoverageReceiptError):
                inspect(archive(observation(0)), change=change)

    def test_changed_attempt_and_future_slot_are_rejected(self):
        with self.assertRaises(receipt.CoverageReceiptError):
            inspect(archive(observation(0)), after_change=lambda r: r.update(run_attempt=3))
        with self.assertRaises(receipt.CoverageReceiptError):
            inspect(archive(observation(1)))

    def test_archive_layout_refused_and_failure_does_not_emit_raw_values(self):
        with self.assertRaises(receipt.CoverageReceiptError):
            inspect(archive(observation(0), name="../inventory-coverage.json"))
        with self.assertRaises(receipt.CoverageReceiptError):
            inspect(archive(observation(0, write_authorized=True)))

    def test_explicit_selection_is_bound_before_download(self):
        raw = archive(observation(0))
        for attempt, digest in ((ATTEMPT + 1, hashlib.sha256(raw).hexdigest()),
                                (ATTEMPT, "0" * 64)):
            get, download, verify, calls = provider(raw)
            with self.assertRaises(receipt.CoverageReceiptError):
                receipt.verify_coverage_run(get, download, verify=verify,
                    repository=REPO, repository_id=RID, workflow_id=WID, run_id=RUN,
                    expected_run_attempt=attempt, expected_digest=digest)
            self.assertNotIn("verify", calls)
            self.assertFalse(any(path.endswith("/zip") for path in calls))

    def test_reviewed_selection_is_strict_and_bounded(self):
        expected = {"run_id": RUN, "run_attempt": ATTEMPT, "archive_sha256": "a" * 64}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "selection.json"
            path.write_text(json.dumps(expected))
            self.assertEqual(receipt.read_selection(path), expected)
            for value in (expected | {"run_id": True}, expected | {"untrusted": True},
                          expected | {"archive_sha256": "invalid"},
                          expected | {"run_attempt": 0}):
                path.write_text(json.dumps(value))
                with self.assertRaises(receipt.CoverageReceiptError):
                    receipt.read_selection(path)
            path.write_text('{"run_id":1,"run_id":2}')
            with self.assertRaises(receipt.CoverageReceiptError):
                receipt.read_selection(path)
            path.write_bytes(b" " * (receipt.SELECTION_LIMIT + 1))
            with self.assertRaises(receipt.CoverageReceiptError):
                receipt.read_selection(path)

    def test_source_pin_refused_before_verification(self):
        raw = archive(observation(0))
        get, download, verify, calls = provider(raw)
        def changed(path, query):
            result = get(path, query)
            if "/contents/" in path:
                result["sha"] = "0" * 40
            return result
        with self.assertRaises(receipt.CoverageReceiptError):
            receipt.verify_coverage_run(changed, download, verify=verify,
                repository=REPO, repository_id=RID, workflow_id=WID, run_id=RUN, expected_run_attempt=ATTEMPT,
        expected_digest=hashlib.sha256(raw).hexdigest())
        self.assertNotIn("verify", calls)


class CoverageProvenanceWorkflowTests(unittest.TestCase):
    def test_coverage_signer_is_separate_and_digest_bound(self):
        path = ROOT / ".github/workflows/inventory-telemetry-coverage.yml"
        workflow = yaml.load(path.read_text(), Loader=yaml.BaseLoader)
        jobs = workflow["jobs"]
        collector = jobs["coverage"]
        self.assertTrue(all(v in ("read", "none") for v in
            collector.get("permissions", workflow["permissions"]).values()))
        signer = jobs["attest"]
        self.assertEqual(signer["needs"], "coverage")
        self.assertEqual(signer["permissions"], {"contents": "read",
            "id-token": "write", "attestations": "write"})
        self.assertIn("refs/heads/main", signer["if"])
        self.assertIn("always()", signer["if"])
        self.assertIn("needs.coverage.outputs.archive-digest", signer["if"])
        self.assertEqual(len(signer["steps"]), 1)
        step = signer["steps"][0]
        self.assertEqual(step["uses"], ATTEST_ACTION)
        self.assertNotIn("run", step)
        self.assertEqual(step["with"]["subject-digest"],
            "sha256:${{ needs.coverage.outputs.archive-digest }}")
        self.assertEqual(step["with"]["subject-name"],
            "inventory-coverage-${{ github.run_id }}-${{ github.run_attempt }}.zip")
        self.assertEqual(collector["outputs"]["archive-digest"],
            "${{ steps.coverage_archive.outputs.artifact-digest }}")

    def test_pins_are_exact_committed_workflow_and_source_bytes(self):
        for path, expected in receipt.PRODUCER_PINS.items():
            raw = (ROOT / path).read_bytes()
            self.assertEqual(hashlib.sha1(b"blob " + str(len(raw)).encode()
                             + b"\0" + raw, usedforsecurity=False).hexdigest(), expected)

    def test_consumer_only_uses_reviewed_selection_or_explicit_dispatch(self):
        path = ROOT / ".github/workflows/inventory-coverage-receipt-canary.yml"
        workflow = yaml.load(path.read_text(), Loader=yaml.BaseLoader)
        self.assertEqual(set(workflow["on"]), {"push", "workflow_dispatch"})
        self.assertEqual(workflow["on"]["push"], {
            "branches": ["main"],
            "paths": ["conductor/tracks/frontier_07_observability_certification_20261113/coverage-receipt-selection.json",
                      ".github/workflows/inventory-coverage-receipt-canary.yml"]})
        self.assertTrue(all(v == "read" for v in workflow["permissions"].values()))
        for name in ("run-id", "run-attempt", "archive-sha256"):
            self.assertEqual(workflow["on"]["workflow_dispatch"]["inputs"][name]["required"],
                             "true")
        job = workflow["jobs"]["receipt"]
        self.assertEqual(job["if"], "github.ref == 'refs/heads/main'")
        for step in job["steps"]:
            if step.get("uses", "").startswith("actions/checkout@"):
                self.assertNotIn("ref", step["with"])
                self.assertEqual(step["with"]["persist-credentials"], "false")

    def test_native_retention_uses_only_ephemeral_storage_and_aggregate_upload(self):
        path = ROOT / ".github/workflows/inventory-coverage-receipt-canary.yml"
        workflow = yaml.load(path.read_text(), Loader=yaml.BaseLoader)
        self.assertEqual(set(workflow["on"]), {"push", "workflow_dispatch"})
        self.assertTrue(all(value == "read" for value in workflow["permissions"].values()))
        steps = workflow["jobs"]["receipt"]["steps"]
        command = next(step["run"] for step in steps if "inventory_coverage_receipt.py" in step.get("run", ""))
        self.assertIn("--retention-rehearsal", command)
        self.assertNotIn("--store", command)
        uploads = [step for step in steps if step.get("uses", "").startswith("actions/upload-artifact@")]
        self.assertEqual(len(uploads), 1)
        self.assertEqual(uploads[0]["with"]["path"],
                         "${{ runner.temp }}/coverage-receipt-verification.json")
