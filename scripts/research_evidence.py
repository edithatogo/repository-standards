"""Offline research evidence envelope and non-executable pipeline diagrams."""

import argparse
import hashlib
import json
import os
import re
import stat
import sys
from collections import deque
from pathlib import Path
from xml.etree import ElementTree as ET

import fastjsonschema

from _schema_validation import SchemaError, compile_schema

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
        compile_schema(schema)(record)
    except (fastjsonschema.JsonSchemaException, SchemaError) as exc:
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


MAX_ARTIFACTS = 128
MAX_ARTIFACT_BYTES = 16 * 1024 * 1024
MAX_BUNDLE_BYTES = 64 * 1024 * 1024


def artifact_references(record):
    """Yield the existing envelope references without inferring their authority."""
    definition = record["definition"]
    for key in ("protocol", "pipeline", "environment", "parameters"):
        yield definition[key]
    yield from definition["inputs"]
    yield from record["attempt"]["evidence"]
    yield from record["attempt"]["outputs"]
    yield from record["diagrams"].values()


def _artifact_parts(locator):
    if (not isinstance(locator, str) or len(locator) > 1024
            or locator.startswith("/") or "\\" in locator
            or any(ord(value) < 32 or ord(value) == 127 for value in locator)):
        raise ValueError("invalid local artifact path")
    parts = locator.split("/")
    if not parts or any(part in {"", ".", ".."} or len(part) > 255 for part in parts):
        raise ValueError("invalid local artifact path")
    return parts


def _open_artifact_root(root):
    """Open every directory component without following links."""
    if os.name != "posix" or not hasattr(os, "O_NOFOLLOW"):
        raise ValueError("artifact verification requires no-follow directory access")
    path = Path(root).absolute()
    if any(part in {".", ".."} for part in path.parts):
        raise ValueError("invalid artifact root")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    descriptor = os.open(path.anchor, flags)
    try:
        for part in path.parts[1:]:
            following = os.open(part, flags, dir_fd=descriptor)
            os.close(descriptor)
            descriptor = following
        return descriptor
    except BaseException:
        os.close(descriptor)
        raise


def _open_artifact(root_descriptor, parts):
    descriptor = os.dup(root_descriptor)
    try:
        for part in parts[:-1]:
            following = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                                dir_fd=descriptor)
            os.close(descriptor)
            descriptor = following
        following = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                            dir_fd=descriptor)
        os.close(descriptor)
        return following
    except BaseException:
        os.close(descriptor)
        raise


def _artifact_identity(root_descriptor, parts):
    descriptor = _open_artifact(root_descriptor, parts)
    try:
        before = os.fstat(descriptor)
        if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1
                or before.st_size > MAX_ARTIFACT_BYTES):
            raise ValueError("artifact is linked, nonregular or oversized")
        digest = hashlib.sha256()
        size = 0
        while raw := os.read(descriptor, 65536):
            size += len(raw)
            if size > MAX_ARTIFACT_BYTES:
                raise ValueError("artifact exceeds size limit")
            digest.update(raw)
        after = os.fstat(descriptor)
        fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns", "st_nlink")
        if size != before.st_size or any(getattr(before, key) != getattr(after, key)
                                        for key in fields):
            raise ValueError("artifact changed during verification")
        # Re-open through the root to detect replacement of the name or an
        # ancestor while the original inode remained readable through its fd.
        current_descriptor = _open_artifact(root_descriptor, parts)
        try:
            current = os.fstat(current_descriptor)
            if any(getattr(before, key) != getattr(current, key) for key in fields):
                raise ValueError("artifact path changed during verification")
        finally:
            os.close(current_descriptor)
        return {"sha256": digest.hexdigest(), "size_bytes": size}
    finally:
        os.close(descriptor)


def verify_artifacts(record, artifact_root):
    """Validate the envelope and bounded local bytes, leaving external claims unverified.

    A remote or explicitly external reference is reported, never fetched. Hash
    equality supplies neither producer authentication nor durable preservation.
    The root and all local path components must be ordinary unlinked directories
    or files; no repository or artifact content is executed. Each file path is
    re-opened after its read, and the root is re-opened after all reads. This is
    not an atomic bundle snapshot or a guarantee against subsequent changes.
    """
    validate(record)
    local = {}
    external = []
    unavailable = []
    count = 0
    for reference in artifact_references(record):
        count += 1
        if count > 4 * MAX_ARTIFACTS:
            raise ValueError("too many artifact references")
        if "sha256" not in reference:
            unavailable.append({"role": reference["role"], "retention": reference["retention"]})
            continue
        locator = reference["locator"]
        if reference["retention"] == "external" or "://" in locator:
            external.append(reference)
            continue
        _artifact_parts(locator)
        if locator in local and local[locator] != reference["sha256"]:
            raise ValueError("conflicting artifact identity")
        local[locator] = reference["sha256"]
        if len(local) > MAX_ARTIFACTS:
            raise ValueError("too many local artifacts")
    identities = []
    total = 0
    try:
        descriptor = _open_artifact_root(artifact_root)
        try:
            root_identity = os.fstat(descriptor)
            for locator, expected in sorted(local.items()):
                identity = _artifact_identity(descriptor, _artifact_parts(locator))
                total += identity["size_bytes"]
                if total > MAX_BUNDLE_BYTES:
                    raise ValueError("artifact bundle exceeds size limit")
                if identity["sha256"] != expected:
                    raise ValueError("artifact digest mismatch")
                identities.append({"locator": locator, **identity})
            current_root = _open_artifact_root(artifact_root)
            try:
                current_identity = os.fstat(current_root)
                if (root_identity.st_dev, root_identity.st_ino) != (
                        current_identity.st_dev, current_identity.st_ino):
                    raise ValueError("artifact root changed during verification")
            finally:
                os.close(current_root)
        finally:
            os.close(descriptor)
    except OSError as exc:
        raise ValueError("artifact unavailable or linked") from exc
    return {
        "schema_version": 1, "envelope_valid": True,
        "run_id": record["run_id"], "attempt_id": record["attempt"]["id"],
        "envelope_sha256": hashlib.sha256(json.dumps(
            record, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
            allow_nan=False).encode("ascii")).hexdigest(),
        "definition_identity_verified": True, "local_path_identity_verified_at_read": True,
        "atomic_bundle_snapshot_verified": False,
        "local_artifacts": identities, "local_bytes": total,
        "external_references_unverified": external,
        "unavailable_references": unavailable,
        "producer_authentication_verified": False,
        "durable_retention_verified": False, "scientific_status_verified": False,
    }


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
    check.add_argument("--artifact-root", type=Path)
    render = sub.add_parser("render")
    render.add_argument("graph", type=Path)
    render.add_argument("directory", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "verify":
            record = load_json(args.record)
            if args.artifact_root is None:
                validate(record)
            else:
                print(json.dumps(verify_artifacts(record, args.artifact_root), sort_keys=True))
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
