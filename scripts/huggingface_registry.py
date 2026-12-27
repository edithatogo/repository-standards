"""Propose a pinned metadata-only change via a dataset-scoped Trusted Publisher."""

from __future__ import annotations

import argparse
import json
import os
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from urllib.parse import quote

import dataset_catalogue as dc

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "profiles/huggingface-registry"
SOURCE = "edithatogo/repository-standards"
WORKFLOW = f"{SOURCE}/.github/workflows/huggingface-registry.yml@refs/heads/main"
TARGET = "edithatogo/dataset-estate-registry"
REPO = {"repo_id": TARGET, "repo_type": "dataset"}
PARENT = "2747e50cdb910bd8d4b22e0eaba1426cfd51e0e5"
TITLE = "Reconcile 31 public dataset listings and validate public access separately"
PR2_TIP = "860c4897de8b63260ab0913c4c0e5a884f58acb6"
PR2_MODE = "accept-pr-2-860c4897"
PR2_EXPIRES = datetime(2026, 12, 27, 12, tzinfo=UTC)
OUTPUT = {
    "catalog.json": "85580185268243e33f7686b20236a17b8b90b84f6fa972ad6ff2cd9c8dab1120",
    "reconciliation-report.md": "22c951852a6c4de89a49439303ece1a0da3c018951828073596fd44608c7af84",
    "validate_registry.py": "4d4c188ad1e41c96e6b728647963f1d729d3794c67c739b596868c7514c78fc0",
}


class Hold(ValueError):
    """A non-sensitive reason suitable for CI logs."""


def require(ok, reason):
    if not ok:
        raise Hold(reason)


def checked(data, digest):
    require(sha256(data).hexdigest() == digest, "Registry input changed")
    return data


def additions():
    rows = json.loads(
        checked(
            (INPUT / "additions.json").read_bytes(),
            "2995b52c21c90e932a6b3ef54b321d793d3ec322b003109c5a3440394fbf4e46",
        )
    )
    dc.unique(rows, "repo_id")
    require(
        rows
        and all(
            r["access"] in {"public", "gated"}
            and r["status"] == "discovery_only"
            and r["rights_status"] == "source_specific_review_required"
            for r in rows
        ),
        "Unreviewed addition",
    )
    return rows


def read(revision, name):
    url = f"{dc.HF}/datasets/{TARGET}/resolve/{quote(revision, safe='')}/{name}"
    return dc.get(url, accept="application/octet-stream")[0]


def verify_files(files):
    require(
        {name: sha256(data).hexdigest() for name, data in files.items()} == OUTPUT,
        "Unexpected file set or bytes",
    )


def readback(revision):
    files = {name: read(revision, name) for name in OUTPUT}
    verify_files(files)
    return files


def listing(api):
    rows = list(api.list_datasets(author=dc.OWNER, expand=["sha", "private", "gated"]))
    require(
        all(r.private is False and dc.SHA.fullmatch(r.sha) for r in rows),
        "Unexpected visibility or missing revision",
    )
    snapshot = {r.id: (r.sha, r.gated) for r in rows}
    require(
        len(snapshot) == len(rows)
        and TARGET in snapshot
        and snapshot[TARGET][1] is False,
        "Ambiguous inventory or restricted registry",
    )
    return rows, snapshot


def build():
    base = checked(
        read(PARENT, "catalog.json"),
        "ce587f57566a6d3e8342e7fdb64eea8a06f3c4c044f3e2706ad0f5b79925b88f",
    )
    report = checked(
        read(PARENT, "reconciliation-report.md"),
        "c46c039a0c9ab63343c86713917914a44d094e90d4dac96d5063730a78d04e7b",
    )
    catalog = json.loads(base)
    catalog["datasets"].extend(additions())
    catalog["generated_at"] = "2026-12-26T07:55:55Z"
    files = {
        "catalog.json": (
            json.dumps(catalog, indent=2, ensure_ascii=False) + "\n"
        ).encode(),
        "reconciliation-report.md": (INPUT / "notice.md").read_bytes()
        + b"\n##"
        + report,
        "validate_registry.py": (ROOT / "scripts/validate_hf_registry.py").read_bytes(),
    }
    verify_files(files)
    return files


def prepare(api):
    from jsonschema import Draft202012Validator
    from validate_hf_registry import validate

    rows, snapshot = listing(api)
    head = snapshot[TARGET][0]
    # A moved head may only acknowledge an already received, byte-identical change.
    received = head != PARENT
    files = readback(head) if received else build()
    schema = json.loads(
        checked(
            read(head, "catalog.schema.json"),
            "92220ad58029e4d21ca3fb5e73c8ea8e45576d9b6ff712292ecbf57ed90b3a6f",
        )
    )
    catalog = json.loads(files["catalog.json"])
    require(Draft202012Validator(schema).is_valid(catalog), "Schema mismatch")
    result = validate(catalog, rows)
    require(result["valid"], "Hub coverage, access or canonical identity changed")
    require(snapshot == listing(api)[1], "Hub listing changed during validation")
    print(
        f"Reviewed {result['live_public_datasets']} public listings and {len(files)} files."
    )
    return None if received else files


def check_identity():
    env = os.environ
    require(
        env.get("GITHUB_ACTIONS") == "true"
        and env.get("GITHUB_REPOSITORY") == SOURCE
        and env.get("GITHUB_REF") == "refs/heads/main"
        and env.get("GITHUB_WORKFLOW_REF") == WORKFLOW
        and env.get("GITHUB_EVENT_NAME") in {"push", "workflow_dispatch", "schedule"}
        and env.get("HF_OIDC_RESOURCE") == "datasets/" + TARGET
        and not any(
            env.get(k)
            for k in (
                "HF_TOKEN",
                "HUGGING_FACE_HUB_TOKEN",
                "HF_OIDC_ID_TOKEN",
                "HF_ENDPOINT",
            )
        ),
        "Requires the trusted main-branch workflow and dataset-scoped OIDC",
    )


def check_upload_plan():
    """Check the Hub's write path without storing a file or sending any file bytes.

    The repository publisher is a workflow identity. Use the documented main
    preupload operation with no create_pr option, which requires push access.
    The separate commit below always sets create_pr=True.
    """
    from huggingface_hub.utils import build_hf_headers, get_session, hf_raise_for_status

    path = "validate_registry.py"
    validator = checked(
        (ROOT / "scripts/validate_hf_registry.py").read_bytes(), OUTPUT[path]
    )

    def plan(*, authenticated):
        return get_session().post(
            f"{dc.HF}/api/datasets/{TARGET}/preupload/main",
            headers=build_hf_headers(token=authenticated),
            json={"files": [{"path": path, "size": len(validator), "sample": ""}]},
            follow_redirects=False,
            timeout=20,
        )

    require(
        plan(authenticated=False).status_code in {401, 403},
        "Could not confirm anonymous upload planning is denied",
    )
    response = plan(authenticated=True)
    if response.status_code >= 400:
        hf_raise_for_status(response)
    require(response.status_code == 200, "Unexpected upload-plan status")
    files = response.json().get("files")
    require(
        isinstance(files, list)
        and len(files) == 1
        and isinstance(files[0], dict)
        and files[0].get("path") == path
        and files[0].get("shouldIgnore") is False
        and files[0].get("uploadMode") == "regular",
        "No matching regular-file upload plan",
    )


def check_parent(api):
    head = api.repo_info(**REPO, revision="main", token=False)
    require(
        head.sha == PARENT and head.private is False and head.gated is False,
        "Registry parent or access changed",
    )


def propose(api, files):
    from huggingface_hub import CommitOperationAdd

    verify_files(files)
    for pr in api.get_repo_discussions(
        **REPO, discussion_type="pull_request", token=False
    ):
        if pr.title == TITLE:
            require(
                pr.status in {"open", "draft"},
                "Prior proposal closed. Review before retrying",
            )
            readback(f"refs/pr/{int(pr.num)}")
            return f"Proposal already exists. Verified Hub PR {int(pr.num)}."
        require(pr.status not in {"open", "draft"}, "Another Hub proposal is open")
    check_parent(api)
    result = api.create_commit(
        **REPO,
        revision="main",
        create_pr=True,
        parent_commit=PARENT,
        commit_message=TITLE,
        commit_description=f"Reviewed public metadata from {SOURCE} at {os.environ['GITHUB_SHA']}. No access or payload changes.",
        operations=[
            CommitOperationAdd(path_in_repo=name, path_or_fileobj=data)
            for name, data in files.items()
        ],
    )
    require(
        result.pr_revision and result.pr_revision.startswith("refs/pr/"),
        "Missing Hub PR reference",
    )
    number = int(result.pr_revision.removeprefix("refs/pr/"))
    readback(f"refs/pr/{number}")
    return f"Opened and verified https://huggingface.co/datasets/{TARGET}/discussions/{number}"


def check_pr2_operator():
    """Only the owner can invoke this temporary command on a fresh manual run."""
    require(
        os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
        and os.environ.get("GITHUB_ACTOR") == "edithatogo"
        and os.environ.get("GITHUB_ACTOR_ID") == "15080672"
        and os.environ.get("GITHUB_TRIGGERING_ACTOR") == "edithatogo"
        and os.environ.get("GITHUB_RUN_ATTEMPT") == "1"
        and datetime.now(UTC) < PR2_EXPIRES,
        "Outside the owner dispatch for PR 2",
    )


def check_pr2(api, files):
    """Check the reviewed immutable commit, including paths outside the allowlist."""
    verify_files(files)
    pr = api.get_discussion_details(**REPO, discussion_num=2, token=False)
    require(
        pr.num == 2
        and pr.status == "open"
        and pr.is_pull_request
        and pr.author == "edithatogo"
        and pr.title == TITLE
        and pr.target_branch == "refs/heads/main"
        and pr.conflicting_files == []
        and [e.oid for e in pr.events if e.type == "commit"] == [PR2_TIP],
        "PR 2 identity or state changed",
    )

    def blobs(ref, expected):
        info = api.repo_info(**REPO, revision=ref, files_metadata=True, token=False)
        require(
            info.sha == expected and info.private is False and info.gated is False,
            "Registry reference or access changed",
        )
        result = {f.rfilename: f.blob_id for f in info.siblings}
        require(
            len(result) == len(info.siblings) and all(result.values()),
            "Incomplete file listing",
        )
        return result

    before = blobs("main", PARENT)
    after = blobs("refs/pr/2", PR2_TIP)
    require(
        before.keys() == after.keys()
        and {k for k in before if before[k] != after[k]} == OUTPUT.keys()
        and readback(PR2_TIP) == files,
        "PR 2 differs from the approved changes",
    )
    check_parent(api)
    require(
        api.repo_info(**REPO, revision="refs/pr/2", token=False).sha == PR2_TIP,
        "PR 2 moved before submission",
    )


def run(mode):
    from huggingface_hub import HfApi
    from huggingface_hub.errors import HfHubHTTPError

    if mode != "check":
        check_identity()
    if mode == PR2_MODE:
        check_pr2_operator()
    files = prepare(HfApi(token=False, endpoint=dc.HF))
    if files is None and mode != "verify":
        return "Reviewed files already present on Hub main. No change."
    if mode == "check":
        return "Read-only validation passed. No authorisation requested."
    api = HfApi(token=True, endpoint=dc.HF)
    try:
        check_upload_plan()
    except HfHubHTTPError as exc:
        response = exc.response
        if (
            mode == "auto"
            and response is not None
            and response.status_code == 400
            and str(response.url) == dc.HF + "/oauth/token"
            and response.json().get("error") == "invalid_grant"
        ):
            return "::warning::Trusted Publisher grant pending or mismatched. No Hub submission."
        status = response.status_code if response is not None else "unavailable"
        raise Hold(f"Publisher preflight failed, HTTP {status}") from None
    confirmation = "Anonymous request denied. Dataset-scoped OIDC upload plan verified."
    if mode == "verify":
        return f"{confirmation} No Hub submission."
    if mode == PR2_MODE:
        check_pr2(api, files)
        check_pr2_operator()
        try:
            api.merge_pull_request(**REPO, discussion_num=2)
        except HfHubHTTPError as exc:
            status = exc.response.status_code if exc.response is not None else "unknown"
            raise Hold(f"Hub PR 2 merge failed, HTTP {status}") from None
        return f"{confirmation} Submitted PR 2 merge. Verify the receiving revision."
    require(
        mode in {"propose", "auto"} and files is not None, "Invalid submission mode"
    )
    try:
        return f"{confirmation} {propose(api, files)}"
    except HfHubHTTPError as exc:
        status = exc.response.status_code if exc.response is not None else "unavailable"
        raise Hold(
            f"Hub proposal failed after upload planning, HTTP {status}"
        ) from None


if __name__ == "__main__":
    from httpx2 import HTTPError
    from huggingface_hub.errors import OIDCError

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "mode",
        choices=["check", "verify", "propose", "auto", PR2_MODE],
        nargs="?",
        default="check",
    )
    try:
        message = run(parser.parse_args().mode)
    except (
        ValueError,
        TypeError,
        LookupError,
        OSError,
        RuntimeError,
        HTTPError,
        OIDCError,
    ) as exc:
        # Do not log registry rows, provider response bodies or credentials.
        reason = str(exc) if isinstance(exc, Hold) else type(exc).__name__
        raise SystemExit(
            f"Registry delivery stopped ({reason}). Check input pins and publisher settings."
        ) from None
    print(message)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as stream:
            stream.write(message.removeprefix("::warning::") + "\n")
