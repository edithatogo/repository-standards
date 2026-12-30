"""Small inert native transport fixtures; no payload execution or release authority."""

import copy
import gzip
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import sec21_artifact_transport as transport

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/supply-chain-evidence.yml"
CANARY = ROOT / ".github/workflows/sec21-artifact-transport-canary.yml"


def inert_archive(archive_format):
    output = io.BytesIO()
    if archive_format == "zip":
        with zipfile.ZipFile(output, "w") as archive:
            archive.writestr(zipfile.ZipInfo("inert.txt"), b"inert native transport fixture\n")
        return output.getvalue()
    with tarfile.open(fileobj=output, mode="w", format=tarfile.USTAR_FORMAT) as archive:
        payload = b"inert native transport fixture\n"
        entry = tarfile.TarInfo("inert.txt")
        entry.size = len(payload)
        entry.mode = 0o644
        archive.addfile(entry, io.BytesIO(payload))
    return gzip.compress(output.getvalue(), mtime=0)


def fixture(archive_format="tar.gz"):
    filename = "sec21_native_fixture." + archive_format
    payload = inert_archive(archive_format)
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        archive.writestr(zipfile.ZipInfo(filename), payload)
    raw = output.getvalue()
    context = {
        "artifact_id": 101, "run_id": 202, "repository_id": 303,
        "head_sha": "a" * 40, "archive_digest": transport.sha256(raw),
        "payload_digest": transport.sha256(payload), "filename": filename,
        "run_attempt": 2, "artifact_kind": "native_binary_archive",
        "expected_size": len(payload),
    }
    metadata = {
        "id": 101, "name": "f05-build-202-2-" + filename,
        "digest": "sha256:" + context["archive_digest"],
        "size_in_bytes": len(raw), "expired": False,
        "workflow_run": {
            "id": 202, "repository_id": 303, "head_repository_id": 303,
            "head_sha": context["head_sha"],
        },
    }
    return payload, raw, metadata, context


class NativeTransportTests(unittest.TestCase):
    def test_both_native_archive_names_preserve_exact_supplied_bytes(self):
        for archive_format in ("tar.gz", "zip"):
            with self.subTest(archive_format=archive_format):
                expected, raw, metadata, context = fixture(archive_format)
                actual, receipt = transport.verify_transport(raw, metadata, **context)
                self.assertEqual(actual, expected)
                self.assertEqual(receipt["payload_filename"], context["filename"])
                self.assertEqual(receipt["payload_bytes"], len(expected))
                self.assertEqual(receipt["artifact_kind"], "native_binary_archive")
                self.assertEqual(receipt["disposition"], "held")
                self.assertEqual(receipt["archive_sha256"], context["archive_digest"])
                self.assertEqual(receipt["payload_sha256"], context["payload_digest"])

    def test_native_mode_is_explicit_and_closed(self):
        _, raw, metadata, context = fixture()
        for kind in ("python_wheel", "directory", "native", None):
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                transport.verify_transport(raw, metadata, **{**context, "artifact_kind": kind})

    def test_native_size_is_independent_required_strict_and_bounded(self):
        payload, raw, metadata, context = fixture()
        for size in (None, True, float(len(payload)), 0, -1, len(payload) + 1,
                     transport.F05_MAX_BYTES + 1):
            with self.subTest(size=size), self.assertRaises(ValueError):
                transport.verify_transport(raw, metadata, **{**context, "expected_size": size})

    def test_native_attempt_is_required_and_strict(self):
        _, raw, metadata, context = fixture()
        for attempt in (None, True, 2.0, 0, 3):
            with self.subTest(attempt=attempt), self.assertRaises(ValueError):
                transport.verify_transport(raw, metadata, **{**context, "run_attempt": attempt})

    def test_only_bounded_flat_native_basenames_are_accepted(self):
        _, raw, metadata, context = fixture()
        for name in ("fixture.whl", "fixture.tar", "subdir/fixture.zip", "fixture.zip\n",
                     "a" * 241 + ".zip", "", None):
            with self.subTest(name=name), self.assertRaises(ValueError):
                transport.verify_transport(raw, metadata, **{**context, "filename": name})

    def test_provider_artifact_repository_run_head_and_attempt_must_match(self):
        _, raw, metadata, context = fixture()
        cases = [
            ("id", 102), ("size_in_bytes", len(raw) + 1), ("expired", True),
            ("name", "f05-build-202-1-" + context["filename"]),
            ("workflow_run.id", 203), ("workflow_run.repository_id", 304),
            ("workflow_run.head_repository_id", 304), ("workflow_run.head_sha", "b" * 40),
        ]
        for key, value in cases:
            actual = copy.deepcopy(metadata)
            if key.startswith("workflow_run."):
                actual["workflow_run"][key.split(".")[1]] = value
            else:
                actual[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                transport.verify_transport(raw, actual, **context)

    def test_expected_provider_ids_do_not_coerce_booleans_or_floats(self):
        _, raw, metadata, context = fixture()
        for key in ("artifact_id", "run_id", "repository_id"):
            for value in (True, float(context[key])):
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    transport.verify_transport(raw, metadata, **{**context, key: value})

    def test_provider_and_independent_archive_digests_both_bind_download(self):
        _, raw, metadata, context = fixture()
        with self.assertRaises(ValueError):
            transport.verify_transport(raw, {**metadata, "digest": "sha256:" + "b" * 64}, **context)
        with self.assertRaises(ValueError):
            transport.verify_transport(raw, metadata, **{**context, "archive_digest": "b" * 64})

    def test_payload_digest_and_exact_outer_members_remain_required(self):
        payload, raw, metadata, context = fixture()
        with self.assertRaises(ValueError):
            transport.verify_transport(raw, metadata, **{**context, "payload_digest": "b" * 64})
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w") as archive:
            archive.writestr(context["filename"], payload)
            archive.writestr("extra.txt", b"ordinary extra file")
        raw = output.getvalue()
        metadata.update(size_in_bytes=len(raw), digest="sha256:" + transport.sha256(raw))
        context["archive_digest"] = transport.sha256(raw)
        with self.assertRaises(ValueError):
            transport.verify_transport(raw, metadata, **context)

    def test_size_limit_uses_a_small_fixture_without_large_compressed_input(self):
        _, raw, metadata, context = fixture()
        with patch.object(transport, "F05_MAX_BYTES", len(raw) - 1), self.assertRaises(ValueError):
            transport.verify_transport(raw, metadata, **context)

    def test_native_transport_does_not_parse_execute_or_qualify_inner_archive(self):
        _, raw, metadata, context = fixture()
        metadata["publish_authorized"] = True
        with patch.object(tarfile, "open", side_effect=AssertionError("inner archive opened")):
            _, receipt = transport.verify_transport(raw, metadata, **context)
        for key in ("publish_authorized", "write_authorized", "hosted_attestation_verified",
                    "native_members_verified", "inventory_completeness_verified",
                    "production_support_approved"):
            self.assertIs(receipt[key], False)
        self.assertEqual(receipt["slsa_level_claim"], "none")

    def test_default_wheel_receipt_retains_the_exact_original_shape(self):
        payload = b"ordinary inert wheel bytes"
        filename = "example-1.2.3-py3-none-any.whl"
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w") as archive:
            archive.writestr(filename, payload)
        raw = output.getvalue()
        _, _, metadata, context = fixture()
        context.pop("artifact_kind")
        context.pop("expected_size")
        context.update(filename=filename, archive_digest=transport.sha256(raw),
                       payload_digest=transport.sha256(payload))
        metadata.update(name="f05-build-202-2-" + filename, size_in_bytes=len(raw),
                        digest="sha256:" + context["archive_digest"])
        actual, receipt = transport.verify_transport(raw, metadata, **context)
        self.assertEqual(actual, payload)
        self.assertEqual(receipt, {
            "schema_version": 1, "status": "transport_verified", "artifact_id": 101,
            "run_id": 202, "repository_id": 303, "provider_head_sha": "a" * 40,
            "archive_sha256": context["archive_digest"], "archive_bytes": len(raw),
            "payload_filename": filename, "run_attempt": 2,
            "payload_sha256": context["payload_digest"], "payload_bytes": len(payload),
            "hosted_attestation_verified": False, "publish_authorized": False,
            "write_authorized": False, "slsa_level_claim": "none",
        })

    def test_native_cli_writes_only_verified_opaque_payload_and_held_receipt(self):
        payload, raw, metadata, context = fixture()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "archive.zip").write_bytes(raw)
            (root / "metadata.json").write_text(json.dumps(metadata))
            command = [sys.executable, "-I", "-B", str(ROOT / "scripts/sec21_artifact_transport.py"),
                       "--archive", str(root / "archive.zip"), "--metadata", str(root / "metadata.json"),
                       "--artifact-id", "101", "--run-id", "202", "--repository-id", "303",
                       "--head-sha", context["head_sha"], "--archive-digest", context["archive_digest"],
                       "--payload-digest", context["payload_digest"], "--filename", context["filename"],
                       "--run-attempt", "2", "--artifact-kind", "native_binary_archive",
                       "--expected-size", str(len(payload)), "--output", str(root / "verified")]
            result = subprocess.run(command, capture_output=True, check=False, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual({p.name for p in (root / "verified").iterdir()},
                             {"payload.native", "transport-receipt.json"})
            self.assertEqual((root / "verified/payload.native").read_bytes(), payload)
            receipt = json.loads((root / "verified/transport-receipt.json").read_text())
            self.assertEqual(receipt["disposition"], "held")
            command[command.index("--expected-size") + 1] = str(len(payload) + 1)
            command[-1] = str(root / "rejected")
            rejected = subprocess.run(command, capture_output=True, check=False, timeout=10)
            self.assertEqual(rejected.returncode, 2)
            self.assertFalse((root / "rejected").exists())


class NativeTransportWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import yaml
        except ImportError:
            raise unittest.SkipTest("PyYAML required for workflow contract checks") from None
        cls.workflow = yaml.load(WORKFLOW.read_text(), Loader=yaml.BaseLoader)
        cls.canary = yaml.load(CANARY.read_text(), Loader=yaml.BaseLoader)

    def guard(self, **overrides):
        script = self.workflow["jobs"]["verify-contract"]["steps"][0]["run"]
        sha = "a" * 40
        env = {
            **os.environ, "EVENT_NAME": "pull_request", "ARTIFACT_ID": "101",
            "ARTIFACT_PATH": "sec21_native_fixture.tar.gz", "ARTIFACT_KIND": "native_binary_archive",
            "ARTIFACT_SIZE": "128", "ARCHIVE_DIGEST": "b" * 64, "PAYLOAD_DIGEST": "c" * 64,
            "CONTRACT_PATH": "", "CONTRACT_SHA256": "", "RETAIN_INVENTORY": "false",
            "TRUSTED_BUILDER_ID": "https://example.invalid/builder", "STANDARDS_REF": "",
            "WORKFLOW_REPOSITORY": "edithatogo/repository-standards",
            "WORKFLOW_FILE_PATH": ".github/workflows/supply-chain-evidence.yml", "WORKFLOW_SHA": sha,
            "WORKFLOW_REF": "edithatogo/repository-standards/.github/workflows/supply-chain-evidence.yml@" + sha,
            "CALLER_REPOSITORY": "edithatogo/repository-standards", "CALLER_REF": "refs/pull/1/merge",
            "CALLER_SHA": sha, **overrides,
        }
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "outputs"
            result = subprocess.run(["bash", "-c", script], env={**env, "GITHUB_OUTPUT": str(output)},
                                    capture_output=True, check=False, timeout=10)
            return result, output.read_text() if output.exists() else ""

    def test_native_guard_accepts_explicit_transport_only_inputs(self):
        result, output = self.guard()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("verify_contract=false", output)

    def test_native_guard_rejects_missing_size_kind_or_mixed_inventory_contract(self):
        for overrides in ({"ARTIFACT_SIZE": ""}, {"ARTIFACT_SIZE": "0"},
                          {"ARTIFACT_SIZE": "67108865"}, {"ARTIFACT_KIND": "python_wheel"},
                          {"ARTIFACT_KIND": "directory"}, {"RETAIN_INVENTORY": "true"},
                          {"CONTRACT_PATH": "contract.json", "CONTRACT_SHA256": "d" * 64}):
            with self.subTest(overrides=overrides):
                result, _ = self.guard(**overrides)
                self.assertEqual(result.returncode, 2)

    def test_wheel_workflow_default_is_preserved_and_native_size_is_separate(self):
        inputs = self.workflow["on"]["workflow_call"]["inputs"]
        self.assertEqual(inputs["artifact-kind"]["default"], "python_wheel")
        self.assertEqual(inputs["artifact-size"]["default"], "")
        result, _ = self.guard(ARTIFACT_KIND="python_wheel", ARTIFACT_SIZE="",
                               ARTIFACT_PATH="example-1.2.3-py3-none-any.whl")
        self.assertEqual(result.returncode, 0, result.stderr)
        result, _ = self.guard(ARTIFACT_KIND="python_wheel", ARTIFACT_SIZE="128",
                               ARTIFACT_PATH="example-1.2.3-py3-none-any.whl")
        self.assertEqual(result.returncode, 2)

    def test_native_route_reuses_download_and_never_enters_wheel_inventory(self):
        steps = self.workflow["jobs"]["evidence"]["steps"]
        for step in steps:
            if any(marker in step.get("run", "") for marker in ("scripts.f05_wheel_inventory", "syft")):
                self.assertEqual(step["if"], "inputs.artifact-kind == 'python_wheel'")
        native = [step for step in steps if step.get("if") == "inputs.artifact-kind == 'native_binary_archive'"]
        self.assertEqual(len(native), 1)
        self.assertIn("transport-receipt.json", native[0]["run"])
        download = [step for step in steps if step.get("id") == "transport"]
        self.assertEqual(len(download), 1)
        for env_key, input_name in (("ARTIFACT_KIND", "artifact-kind"), ("ARTIFACT_SIZE", "artifact-size")):
            expected = "${{ inputs." + input_name + " }}"
            self.assertEqual(download[0]["env"][env_key], expected)
            self.assertEqual(self.workflow["jobs"]["verify-contract"]["steps"][0]["env"][env_key], expected)
        self.assertIn("--artifact-kind", download[0]["run"])
        self.assertIn("--expected-size", download[0]["run"])

    def test_inert_native_canary_reuses_the_same_read_only_producer(self):
        job = self.canary["jobs"]["verify-native-transport"]
        self.assertEqual(job["uses"], "./.github/workflows/supply-chain-evidence.yml")
        self.assertEqual(job["with"]["artifact-kind"], "native_binary_archive")
        self.assertIn("artifact-size", job["with"])
        self.assertNotIn("retain-inventory", job["with"])
        self.assertEqual(job["permissions"], {"contents": "read", "actions": "read"})
        self.assertEqual(self.canary["permissions"], {"contents": "read", "actions": "read"})

    def test_actual_native_canary_fixture_step_binds_its_small_inert_payload(self):
        step = self.canary["jobs"]["build-native-fixture"]["steps"][0]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / "outputs"
            env = {**os.environ, "RUNNER_TEMP": directory, "GITHUB_OUTPUT": str(output),
                   "PATH": str(Path(sys.executable).parent) + os.pathsep + os.environ.get("PATH", "")}
            result = subprocess.run(["bash", "-c", step["run"]], env=env,
                                    capture_output=True, check=False, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)
            payload = (root / "sec21_native_fixture.tar.gz").read_bytes()
            self.assertLess(len(payload), 1024)
            values = dict(line.split("=", 1) for line in output.read_text().splitlines())
            self.assertEqual(values, {"payload-size": str(len(payload)),
                                      "payload-digest": transport.sha256(payload)})
            with tarfile.open(fileobj=io.BytesIO(payload), mode="r:gz") as archive:
                members = archive.getmembers()
                self.assertEqual([member.name for member in members], ["inert.txt"])
                self.assertTrue(members[0].isreg())
                self.assertEqual(members[0].mode, 0o644)
                self.assertEqual(archive.extractfile(members[0]).read(),
                                 b"Inert native transport fixture; not executable code.\n")


if __name__ == "__main__":
    unittest.main()
