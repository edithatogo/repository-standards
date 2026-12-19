import copy
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from research_evidence import (_open_artifact_root, artifact_references, definition_id, load_json, main,
                               render_pipeline, validate, verify_artifacts)


def reference(role):
    return {"role": role, "locator": "fixture/" + role, "revision": "a" * 40,
            "sha256": "b" * 64, "retention": "retained"}


def fixture():
    definition = {
        "repository": "example/research", "source_revision": "c" * 40,
        "protocol": reference("protocol"), "inputs": [reference("inputs")],
        "pipeline": reference("pipeline"), "environment": reference("environment"),
        "parameters": reference("parameters"),
    }
    return {"schema_version": 1, "experiment_id": "synthetic-check",
            "record_mode": "prospective", "definition": definition,
            "run_id": definition_id(definition),
            "attempt": {"id": "attempt-1", "observed_at": "2026-12-06T00:00:00Z",
                        "execution_status": "failed", "scientific_status": "not_assessed",
                        "publication_status": "not_published", "evidence": [reference("receipt")],
                        "outputs": [reference("aggregate")], "limitations": ["Synthetic only."]},
            "diagrams": {"bpmn": reference("bpmn"), "mermaid": reference("mermaid"),
                         "erd": reference("erd")}}


class EvidenceTests(unittest.TestCase):
    def test_valid_and_order_independent_definition(self):
        obj = fixture()
        validate(obj)
        self.assertEqual(obj["run_id"], definition_id(dict(reversed(list(obj["definition"].items())))))
        other = copy.deepcopy(obj)
        other["attempt"]["id"] = "attempt-2"
        validate(other)
        self.assertEqual(other["run_id"], obj["run_id"])

    def test_definition_change_requires_new_identity(self):
        obj = fixture()
        obj["definition"]["inputs"][0]["sha256"] = "d" * 64
        with self.assertRaises(ValueError):
            validate(obj)
        obj["run_id"] = definition_id(obj["definition"])
        validate(obj)

    def test_holds_and_private_references_do_not_expose_hashes(self):
        obj = fixture()
        obj["definition"]["inputs"] = [{"role": "input", "retention": "withheld", "reason": "restricted"}]
        obj["run_id"] = definition_id(obj["definition"])
        validate(obj)
        obj["definition"]["inputs"][0]["sha256"] = "d" * 64
        obj["run_id"] = definition_id(obj["definition"])
        with self.assertRaises(ValueError):
            validate(obj)

    def test_missing_diagrams_mutable_revision_and_duplicate_roles_rejected(self):
        for change in (
            lambda x: x["diagrams"].pop("bpmn"),
            lambda x: x["definition"].update(source_revision="main"),
            lambda x: x["definition"]["inputs"].append(reference("inputs")),
            lambda x: x["attempt"].update(execution_status="success"),
            lambda x: x["attempt"]["outputs"][0].update(sha256="0" * 64),
        ):
            obj = fixture()
            change(obj)
            obj["run_id"] = definition_id(obj["definition"])
            with self.assertRaises(ValueError):
                validate(obj)

    def test_json_rejects_duplicate_and_nonfinite(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "run.json"
            for raw in ('{"x":1,"x":2}', '{"x":NaN}'):
                path.write_text(raw)
                with self.assertRaises(ValueError):
                    load_json(path)

    def test_diagrams_share_step_identity_and_are_deterministic(self):
        graph = {"steps": [{"id": "Acquire", "label": "Acquire inputs"},
                           {"id": "Check", "label": "Check & record"}],
                 "edges": [{"from": "Acquire", "to": "Check"}]}
        first = render_pipeline(graph)
        self.assertEqual(first, render_pipeline(graph))
        self.assertIn('id="Acquire"', first[0])
        self.assertIn('Check &amp; record', first[0])
        self.assertIn('Acquire --> Check', first[1])
        self.assertIn('RUN ||--o{ ATTEMPT', first[2])
        root = ET.fromstring(first[0])
        ns = {"bpmn": "http://www.omg.org/spec/BPMN/20100524/MODEL"}
        self.assertEqual(root.find("bpmn:process", ns).get("isExecutable"), "false")
        ids = [node.get("id") for node in root.iter() if node.get("id") is not None]
        self.assertEqual(len(ids), len(set(ids)))
        for flow in root.findall(".//bpmn:sequenceFlow", ns):
            self.assertIn(flow.get("sourceRef"), ids)
            self.assertIn(flow.get("targetRef"), ids)
        invalid = copy.deepcopy(graph)
        invalid["steps"][0]["id"] = "Flow_1"
        with self.assertRaises(ValueError):
            render_pipeline(invalid)
        for edge in ({"from": "Check", "to": "Acquire"}, {"from": "Check", "to": "Unknown"}):
            invalid = copy.deepcopy(graph)
            invalid["edges"].append(edge)
            with self.assertRaises(ValueError):
                render_pipeline(invalid)



@unittest.skipUnless(os.name == "posix" and hasattr(os, "O_NOFOLLOW"), "POSIX artifact reader")
class ArtifactTests(unittest.TestCase):
    def bundle(self, root):
        obj = fixture()
        for ref in artifact_references(obj):
            path = root / ref["locator"]
            path.parent.mkdir(parents=True, exist_ok=True)
            raw = ("fixture " + ref["role"] + "\n").encode()
            path.write_bytes(raw)
            ref["sha256"] = hashlib.sha256(raw).hexdigest()
        obj["run_id"] = definition_id(obj["definition"])
        return obj

    def test_all_local_hashes_are_checked_without_authority_claims(self):
        with tempfile.TemporaryDirectory() as directory:
            obj = self.bundle(Path(directory))
            result = verify_artifacts(obj, directory)
            self.assertTrue(result["envelope_valid"])
            self.assertEqual(len(result["local_artifacts"]), 10)
            self.assertGreater(result["local_bytes"], 0)
            self.assertFalse(result["producer_authentication_verified"])
            self.assertFalse(result["durable_retention_verified"])
            self.assertFalse(result["scientific_status_verified"])
            self.assertEqual(result["external_references_unverified"], [])
            self.assertEqual(result["unavailable_references"], [])

    def test_external_and_held_references_are_explicitly_unverified(self):
        with tempfile.TemporaryDirectory() as directory:
            obj = self.bundle(Path(directory))
            obj["definition"]["pipeline"].update(
                locator="https://example.test/immutable/pipeline", retention="external")
            obj["diagrams"]["bpmn"] = {
                "role": "bpmn", "retention": "held", "reason": "not generated"}
            obj["attempt"]["outputs"][0].update(locator="hf://owner/repo/immutable/result")
            obj["run_id"] = definition_id(obj["definition"])
            result = verify_artifacts(obj, directory)
            self.assertEqual(len(result["local_artifacts"]), 7)
            self.assertEqual(len(result["external_references_unverified"]), 2)
            self.assertEqual(result["unavailable_references"],
                             [{"role": "bpmn", "retention": "held"}])

    def test_missing_altered_and_conflicting_artifacts_fail(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            obj = self.bundle(root)
            path = root / "fixture/aggregate"
            path.unlink()
            with self.assertRaises(ValueError):
                verify_artifacts(obj, root)
            path.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "digest"):
                verify_artifacts(obj, root)
            changed = copy.deepcopy(obj)
            changed["attempt"]["outputs"].append({
                **changed["attempt"]["outputs"][0],
                "role": "conflict", "sha256": "d" * 64})
            with self.assertRaisesRegex(ValueError, "conflicting"):
                verify_artifacts(changed, root)

    def test_invalid_paths_and_symlink_ancestors_fail(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            obj = self.bundle(root)
            for locator in ("../outside", "/absolute", "fixture//aggregate",
                            "fixture/../aggregate", "fixture/./aggregate",
                            "fixture\\aggregate", "fixture/aggregate\x00"):
                changed = copy.deepcopy(obj)
                changed["attempt"]["outputs"][0]["locator"] = locator
                with self.subTest(locator=locator), self.assertRaises(ValueError):
                    verify_artifacts(changed, root)
            real = root / "fixture"
            moved = root / "real"
            real.rename(moved)
            real.symlink_to(moved, target_is_directory=True)
            with self.assertRaises(ValueError):
                verify_artifacts(obj, root)
            alias = root / "alias"
            alias.symlink_to(root, target_is_directory=True)
            with self.assertRaises(ValueError):
                verify_artifacts(obj, alias)

    def test_linked_and_nonregular_files_are_rejected_without_blocking(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            obj = self.bundle(root)
            target = root / "fixture/aggregate"
            other = root / "other"
            target.rename(other)
            target.symlink_to(other)
            with self.assertRaises(ValueError):
                verify_artifacts(obj, root)
            target.unlink()
            os.link(other, target)
            with self.assertRaises(ValueError):
                verify_artifacts(obj, root)
            target.unlink()
            os.mkfifo(target)
            with self.assertRaises(ValueError):
                verify_artifacts(obj, root)
            target.unlink()
            target.mkdir()
            with self.assertRaises(ValueError):
                verify_artifacts(obj, root)

    def test_file_bundle_and_inventory_limits_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            obj = self.bundle(Path(directory))
            for name in ("MAX_ARTIFACT_BYTES", "MAX_BUNDLE_BYTES", "MAX_ARTIFACTS"):
                with self.subTest(limit=name), patch("research_evidence." + name, 1):
                    with self.assertRaises(ValueError):
                        verify_artifacts(obj, directory)

    def test_concurrent_file_change_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            obj = self.bundle(root)
            before = (root / "fixture/aggregate").stat()
            fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns", "st_nlink")
            after = SimpleNamespace(**{key: getattr(before, key) for key in fields})
            after.st_mtime_ns += 1
            with patch("research_evidence.os.fstat", side_effect=[root.stat(), before, after]):
                with self.assertRaisesRegex(ValueError, "changed"):
                    verify_artifacts(obj, root)


    def test_attempt_and_entire_envelope_are_bound_in_the_report(self):
        with tempfile.TemporaryDirectory() as directory:
            obj = self.bundle(Path(directory))
            first = verify_artifacts(obj, directory)
            changed = copy.deepcopy(obj)
            changed["attempt"]["id"] = "attempt-2"
            second = verify_artifacts(changed, directory)
            self.assertEqual(first["run_id"], second["run_id"])
            self.assertEqual(first["attempt_id"], "attempt-1")
            self.assertEqual(second["attempt_id"], "attempt-2")
            self.assertNotEqual(first["envelope_sha256"], second["envelope_sha256"])
            expected = json.dumps(
                changed, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                allow_nan=False).encode("ascii")
            self.assertEqual(second["envelope_sha256"], hashlib.sha256(expected).hexdigest())
            self.assertFalse(second["atomic_bundle_snapshot_verified"])

    def test_replaced_path_ancestor_and_root_are_rejected(self):
        for replacement in ("ancestor", "root"):
            with self.subTest(replacement=replacement), tempfile.TemporaryDirectory() as directory:
                root = Path(directory) / "bundle"
                root.mkdir()
                obj = self.bundle(root)
                original_read = os.read
                replaced = False

                def replace_after_read(descriptor, size):
                    nonlocal replaced
                    raw = original_read(descriptor, size)
                    if raw and not replaced:
                        replaced = True
                        target = root / "fixture" if replacement == "ancestor" else root
                        displaced = Path(directory) / "displaced"
                        target.rename(displaced)
                        shutil.copytree(displaced, target)
                    return raw

                with patch("research_evidence.os.read", side_effect=replace_after_read):
                    with self.assertRaisesRegex(ValueError, "changed"):
                        verify_artifacts(obj, root)

    def test_reference_count_and_unsupported_host_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            obj = self.bundle(Path(directory))
            changed = copy.deepcopy(obj)
            changed["definition"]["inputs"].extend(
                {"role": f"held-{index}", "retention": "held", "reason": "bounded fixture"}
                for index in range(503))
            changed["run_id"] = definition_id(changed["definition"])
            with self.assertRaisesRegex(ValueError, "too many artifact references"):
                verify_artifacts(changed, directory)
            with patch("research_evidence.os.name", "nt"):
                with self.assertRaisesRegex(ValueError, "no-follow"):
                    _open_artifact_root(directory)

    def test_invalid_envelope_cannot_be_rescued_by_matching_files(self):
        with tempfile.TemporaryDirectory() as directory:
            obj = self.bundle(Path(directory))
            obj["run_id"] = "sha256:" + "0" * 64
            with self.assertRaises(ValueError):
                verify_artifacts(obj, directory)

    def test_cli_schema_and_artifact_modes_preserve_the_existing_interface(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            obj = self.bundle(root)
            record = root / "run.json"
            record.write_text(json.dumps(obj), encoding="utf-8")
            for extra in ([], ["--artifact-root", str(root)]):
                output = io.StringIO()
                with patch.object(sys, "argv", ["research_evidence.py", "verify", str(record), *extra]):
                    with redirect_stdout(output):
                        self.assertEqual(main(), 0)
                if extra:
                    self.assertTrue(json.loads(output.getvalue())["envelope_valid"])
                else:
                    self.assertEqual(output.getvalue(), "")
            (root / "fixture/aggregate").unlink()
            with patch.object(sys, "argv", ["research_evidence.py", "verify",
                                            str(record), "--artifact-root", str(root)]):
                with redirect_stderr(io.StringIO()):
                    self.assertEqual(main(), 1)


if __name__ == "__main__":
    unittest.main()
