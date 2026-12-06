import copy
import sys
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from research_evidence import definition_id, validate, load_json, render_pipeline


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


if __name__ == "__main__":
    unittest.main()
