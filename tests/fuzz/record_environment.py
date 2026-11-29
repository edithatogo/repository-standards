"""Record public source and local image identities without token dumps."""

import argparse
import json
import os
import subprocess
from pathlib import Path


BUILDER = "gcr.io/oss-fuzz-base/base-builder-python@sha256:21f6fab17ace4dc76e1c56de91ee95d3d03da021df94b41056ba036f6c6f55e9"
REQUIRED_IMAGES = (
    BUILDER,
    "gcr.io/oss-fuzz-base/clusterfuzzlite-build-fuzzers:v1",
    "gcr.io/oss-fuzz-base/clusterfuzzlite-run-fuzzers:v1",
)


def command(arguments):
    return subprocess.run(arguments, capture_output=True, text=True,
                          timeout=60, check=False)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("before", "after"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    args = parser.parse_args(argv)
    images = []
    complete = True
    for reference in REQUIRED_IMAGES:
        found = command(["docker", "image", "inspect", reference])
        if found.returncode:
            images.append({"requested": reference, "status": "unavailable"})
            complete = False
            continue
        value = json.loads(found.stdout)[0]
        digests = value.get("RepoDigests", [])
        images.append({"requested": reference, "status": "observed",
                       "image_id": value["Id"], "repo_digests": digests})
        complete = complete and bool(digests)

    listing = command(["docker", "image", "ls", "--filter",
                       "reference=gcr.io/oss-fuzz-base/*", "--format", "{{.ID}}"])
    observed = []
    for image_id in sorted(set(listing.stdout.split())):
        found = command(["docker", "image", "inspect", image_id])
        if found.returncode == 0:
            value = json.loads(found.stdout)[0]
            observed.append({"image_id": value["Id"],
                             "repo_tags": value.get("RepoTags", []),
                             "repo_digests": value.get("RepoDigests", [])})
    head = command(["git", "-C", str(args.source), "rev-parse", "HEAD"])
    record = {
        "phase": args.phase,
        "repository": os.environ.get("GITHUB_REPOSITORY"),
        "workflow_commit": os.environ.get("GITHUB_SHA"),
        "checked_out_commit": head.stdout.strip() if head.returncode == 0 else None,
        "run_id": os.environ.get("GITHUB_RUN_ID"),
        "run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
        "event": os.environ.get("GITHUB_EVENT_NAME"),
        "required_image_identities_observed": complete,
        "images": images,
        "other_oss_fuzz_images": observed,
        "transitive_action_images_use_mutable_tags": True,
        "executed_container_identity_attested": False,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n",
                           encoding="utf-8")
    print(json.dumps(record, sort_keys=True))
    # The runtime intentionally removes builder images. Missing post-run images
    # are explicit observations; complete pre-run identities remain required.
    return 2 if args.phase == "before" and (not complete or head.returncode) else 0


if __name__ == "__main__":
    raise SystemExit(main())
