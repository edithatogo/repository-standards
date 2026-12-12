"""Record public source and local image identities without token dumps."""

import argparse
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
from pathlib import Path


ACTION_IMAGES = (
    "gcr.io/oss-fuzz-base/clusterfuzzlite-build-fuzzers:v1",
    "gcr.io/oss-fuzz-base/clusterfuzzlite-run-fuzzers:v1",
)


def builder_source(source):
    """Read the one literal, digest-pinned builder from its canonical source."""
    directory = source / ".clusterfuzzlite"
    dockerfile = directory / "Dockerfile"
    try:
        if (source.is_symlink() or directory.is_symlink() or dockerfile.is_symlink()
                or not stat.S_ISREG(dockerfile.stat().st_mode)):
            raise ValueError("invalid_builder_source")
        with dockerfile.open("rb") as stream:
            raw = stream.read(64 * 1024 + 1)
        if len(raw) > 64 * 1024:
            raise ValueError("invalid_builder_source")
        text = raw.decode("utf-8").replace("\r\n", "\n")
        if any(character.isspace() and character not in " \t\n" for character in text):
            raise ValueError("invalid_builder_source")
        # This fixed source permits only LF/CRLF and ASCII space/tab whitespace,
        # including comments: Docker can interpret their text as directives.
        lines = [line.strip(" \t") for line in text.split("\n")
                 if line.strip(" \t") and not line.lstrip(" \t").startswith("#")]
    except (OSError, UnicodeError):
        raise ValueError("invalid_builder_source") from None
    # This fixed single-stage file needs no ARG expansion, custom frontend,
    # platform selector, alias or Dockerfile execution to resolve its builder.
    # Reject continuations and unsupported instruction boundaries before they
    # can conceal another stage from the physical-line FROM count.
    match = re.fullmatch(
        r"FROM[ \t]+(gcr\.io/oss-fuzz-base/base-builder-python@sha256:[0-9a-f]{64})",
        lines[0] if lines else "",
    )
    if (match is None
            or any(line.endswith("\\")
                   or re.fullmatch(r"[A-Za-z]+[ \t]+.+", line) is None
                   for line in lines)
            or sum(re.match(r"(?i:FROM)(?:[ \t]|$)", line) is not None
                   for line in lines) != 1
            or re.search(r"(?mi)^[ \t]*#[ \t]*(?:syntax|escape)[ \t]*=", text)):
        raise ValueError("invalid_builder_source")
    return {"path": ".clusterfuzzlite/Dockerfile", "reference": match[1],
            "sha256": hashlib.sha256(raw).hexdigest()}


def command(arguments):
    return subprocess.run(arguments, capture_output=True, text=True,
                          timeout=60, check=False)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("before", "after"))
    parser.add_argument("--output", type=Path)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--print-builder", action="store_true")
    args = parser.parse_args(argv)
    if args.print_builder:
        if args.phase is not None or args.output is not None:
            parser.error("--print-builder cannot be combined with --phase or --output")
    elif args.phase is None or args.output is None:
        parser.error("--phase and --output are required for an observation")
    try:
        builder = builder_source(args.source)
    except ValueError:
        print("Invalid receipt-fuzz builder source", file=sys.stderr)
        return 2
    if args.print_builder:
        print(builder["reference"])
        return 0
    images = []
    complete = True
    for reference in (builder["reference"], *ACTION_IMAGES):
        found = command(["docker", "image", "inspect", reference])
        if found.returncode:
            images.append({"requested": reference, "status": "unavailable"})
            complete = False
            continue
        value = json.loads(found.stdout)[0]
        digests = value.get("RepoDigests", [])
        matched = reference != builder["reference"] or (
            type(digests) is list and reference in digests
        )
        images.append({"requested": reference,
                       "status": "observed" if matched else "mismatched",
                       "image_id": value["Id"], "repo_digests": digests})
        complete = complete and bool(digests) and matched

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
        "builder_source": builder,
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
