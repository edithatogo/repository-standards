"""Offline research evidence envelope and non-executable pipeline diagrams."""

import argparse
import hashlib
import json
import re
import sys
from collections import deque
from pathlib import Path
from xml.etree import ElementTree as ET

import fastjsonschema

ROOT = Path(__file__).resolve().parents[1]
MAX_JSON = 4 * 1024 * 1024


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate JSON key")
        obj[key] = value
    return obj


def reject_constant(_value):
    raise ValueError("nonfinite JSON value")


def load_json(path):
    with Path(path).open("rb") as stream:
        raw = stream.read(MAX_JSON + 1)
    if len(raw) > MAX_JSON:
        raise ValueError("JSON exceeds size limit")
    return json.loads(raw, object_pairs_hook=unique_object, parse_constant=reject_constant)


def definition_id(definition):
    content = json.dumps(definition, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=True, allow_nan=False).encode("ascii")
    return "sha256:" + hashlib.sha256(content).hexdigest()


def validate(record):
    schema = load_json(ROOT / "schemas/research-evidence-run.schema.json")
    try:
        fastjsonschema.compile(schema)(record)
    except fastjsonschema.JsonSchemaException as exc:
        raise ValueError("invalid evidence envelope") from exc
    if record["run_id"] != definition_id(record["definition"]):
        raise ValueError("definition identity mismatch")
    definition = record["definition"]
    if not definition["source_revision"].strip("0"):
        raise ValueError("zero source revision")
    groups = [definition["inputs"], record["attempt"]["outputs"],
              record["attempt"]["evidence"], list(record["diagrams"].values()),
              [definition[key] for key in ("protocol", "pipeline", "environment", "parameters")]]
    for group in groups:
        if len({ref["role"] for ref in group}) != len(group):
            raise ValueError("duplicate artifact role")
        for ref in group:
            if "sha256" in ref and (not ref["sha256"].strip("0") or
                    ref["revision"].strip().lower() in {"", "main", "master", "head", "latest", "current"}):
                raise ValueError("unbound artifact identity")


NS = {
    "bpmn": "http://www.omg.org/spec/BPMN/20100524/MODEL",
    "bpmndi": "http://www.omg.org/spec/BPMN/20100524/DI",
    "dc": "http://www.omg.org/spec/DD/20100524/DC",
    "di": "http://www.omg.org/spec/DD/20100524/DI",
}


def element(parent, ns, tag, **attrs):
    return ET.SubElement(parent, "{" + NS[ns] + "}" + tag, attrs)


ERD = """erDiagram
    EXPERIMENT ||--o{ RUN : defines
    RUN ||--o{ ATTEMPT : executed_as
    RUN ||--o{ INPUT : binds
    RUN ||--|| PIPELINE : binds
    PIPELINE ||--o{ STEP : contains
    PIPELINE ||--o{ DIAGRAM : describes
    ATTEMPT ||--o{ OUTPUT : produces
    ATTEMPT ||--o{ EVIDENCE : records
"""


def render_pipeline(graph):
    """Render a bounded acyclic descriptive graph, not an executable process."""
    steps = graph["steps"]
    edges = graph["edges"]
    if not 1 <= len(steps) <= 100 or len(edges) > 300:
        raise ValueError("graph size outside bounded renderer")
    labels = {}
    for step in steps:
        key, label = step["id"], step["label"]
        if (not re.fullmatch(r"[A-Z][A-Za-z0-9_]{0,39}", key) or key in labels or
                key in {"Start", "Finish", "Definitions_1", "Process_1", "Diagram_1", "Plane_1"} or
                key.startswith(("Flow_", "Shape_", "Edge_")) or not re.fullmatch(r"[A-Za-z0-9 ,.&()/+:_-]{1,120}", label)):
            raise ValueError("invalid or duplicate step")
        labels[key] = label
    links = [(edge["from"], edge["to"]) for edge in edges]
    if len(set(links)) != len(links) or any(a not in labels or b not in labels for a, b in links):
        raise ValueError("duplicate or unknown edge")
    incoming = {key: sum(b == key for _, b in links) for key in labels}
    roots = [key for key in labels if incoming[key] == 0]
    queue = deque(roots)
    order = []
    while queue:
        key = queue.popleft()
        order.append(key)
        for a, b in links:
            if a == key:
                incoming[b] -= 1
                if incoming[b] == 0:
                    queue.append(b)
    if len(order) != len(labels):
        raise ValueError("pipeline cycle")
    leaves = [key for key in labels if not any(a == key for a, _ in links)]
    all_links = [("Start", key) for key in roots] + links + [(key, "Finish") for key in leaves]
    for prefix, uri in NS.items():
        ET.register_namespace(prefix, uri)
    root = ET.Element("{" + NS["bpmn"] + "}definitions", {
        "id": "Definitions_1", "targetNamespace": "urn:research-evidence:pipeline:v1"})
    process = element(root, "bpmn", "process", id="Process_1", isExecutable="false")
    element(process, "bpmn", "startEvent", id="Start", name="Start")
    for key in order:
        element(process, "bpmn", "task", id=key, name=labels[key])
    element(process, "bpmn", "endEvent", id="Finish", name="Finish")
    flows = []
    for i, (a, b) in enumerate(all_links, 1):
        flow = f"Flow_{i}"
        element(process, "bpmn", "sequenceFlow", id=flow, sourceRef=a, targetRef=b)
        flows.append((flow, a, b))
    diagram = element(root, "bpmndi", "BPMNDiagram", id="Diagram_1")
    plane = element(diagram, "bpmndi", "BPMNPlane", id="Plane_1", bpmnElement="Process_1")
    positions = {}
    for i, key in enumerate(["Start", *order, "Finish"]):
        x, y, w, h = 40 + 220 * i, 80, 180, 80
        if key in {"Start", "Finish"}:
            y, w, h = 102, 36, 36
        positions[key] = (x, y, w, h)
        shape = element(plane, "bpmndi", "BPMNShape", id=f"Shape_{key}", bpmnElement=key)
        element(shape, "dc", "Bounds", x=str(x), y=str(y), width=str(w), height=str(h))
    for flow, a, b in flows:
        edge = element(plane, "bpmndi", "BPMNEdge", id=f"Edge_{flow}", bpmnElement=flow)
        x, y, w, h = positions[a]
        xx, yy, _, hh = positions[b]
        for px, py in ((x + w, y + h // 2), (xx, yy + hh // 2)):
            element(edge, "di", "waypoint", x=str(px), y=str(py))
    ET.indent(root, space="  ")
    bpmn = '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode") + "\n"
    mermaid = 'flowchart LR\n    Start([Start])\n'
    mermaid += "".join(f'    {key}["{labels[key]}"]\n' for key in order)
    mermaid += '    Finish([Finish])\n'
    mermaid += "".join(f"    {a} --> {b}\n" for a, b in all_links)
    return bpmn, mermaid, ERD


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("verify")
    check.add_argument("record", type=Path)
    render = sub.add_parser("render")
    render.add_argument("graph", type=Path)
    render.add_argument("directory", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "verify":
            validate(load_json(args.record))
        else:
            rendered = render_pipeline(load_json(args.graph))
            # Only create new files; do not overwrite prior diagram evidence.
            for filename, content in zip(("pipeline.bpmn", "pipeline.mmd", "lineage.mmd"), rendered, strict=True):
                with (args.directory / filename).open("x", encoding="utf-8") as stream:
                    stream.write(content)
    except (ValueError, TypeError, KeyError, OSError, RecursionError):
        print("Research evidence validation/rendering failed.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
