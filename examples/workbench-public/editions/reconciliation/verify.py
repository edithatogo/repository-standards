# SPDX-License-Identifier: Apache-2.0
"""Read-only artefact and result replay. No network, account or Git checkout."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from xml.etree import ElementTree
from replay import run, BASE as ROOT


def check(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256((ROOT/path).read_bytes()).hexdigest()


def main():
    manifest = (ROOT/"SHA256SUMS").read_text().splitlines()
    paths = set()
    for line in manifest:
        digest,name = line.split("  ",1)
        check(name not in paths and (ROOT/name).resolve().is_relative_to(ROOT), "Bad name")
        check(sha(name)==digest,"Changed file "+name)
        paths.add(name)
    for filename, data in run().items():
        name = ("review/" if filename.startswith("unlabelled") else "results/") + filename
        check(name in paths and (ROOT/name).read_bytes()==data.encode(),"Replay mismatch "+name)
    evidence = json.loads((ROOT/"evidence.json").read_text())
    definition = evidence["definition"]
    canonical = json.dumps(definition,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    check(evidence["run_id"]=="sha256:"+hashlib.sha256(canonical).hexdigest(),"Run identity")
    def walk(obj):
        if isinstance(obj,dict):
            if "locator" in obj:
                name=obj["locator"]
                check(name in paths and sha(name)==obj["sha256"],"Unbound reference "+name)
            for value in obj.values():
                walk(value)
        if isinstance(obj,list):
            for value in obj:
                walk(value)
    walk(evidence)
    ElementTree.parse(ROOT/"diagrams/pipeline.bpmn")
    print(len(paths),"files verified. All generated data replayed.",flush=True)
    subprocess.run([sys.executable,"-B",str(ROOT/"test_review.py")],check=True)
    if sys.argv[1:] == ["--f04"]:
        subprocess.run([sys.executable,"-B",str(ROOT/"scripts/research_evidence.py"),"verify",str(ROOT/"evidence.json")],check=True)
        print("F04 format and definition identity verified.")
    elif sys.argv[1:]:
        raise ValueError("Use --f04 for additional validation")


if __name__ == "__main__":
    main()
