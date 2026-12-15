"""Select an immutable policy from self-bound workflow identity or an ancestor pin."""
from __future__ import annotations

from pathlib import Path
import re
import subprocess
import sys


WORKFLOW = ".github/workflows/reusable-ai-sec-pipeline.yml"
CENTRAL_REPOSITORY = b"edithatogo/repository-standards"
SHA = re.compile(r"[0-9a-f]{40}")
PIN = re.compile(rb"^          ref: ([0-9a-f]{40})$", re.MULTILINE)
SELF_BOUND_REF = re.compile(
    rb"^          ref: \$\{\{ steps\.policy_identity\.outputs\.sha \}\}$",
    re.MULTILINE,
)
POLICY_REPO_LINE = re.compile(
    rb"^          repository: edithatogo/repository-standards$",
    re.MULTILINE,
)
POLICY_PATH_LINE = re.compile(rb"^          path: policy$", re.MULTILINE)
STEP_SPLIT = re.compile(rb"(?=^      - )", re.MULTILINE)
ANY_REF_LINE = re.compile(rb"^          ref: .*$", re.MULTILINE)
CHECKOUT_USES_LINE = re.compile(
    rb"^        uses: actions/checkout@[0-9a-f]{40}(?:\s+#.*)?$",
    re.MULTILINE,
)
RUN_BLOCK = re.compile(rb"^        run: \|\n((?:          .*|\n)*)", re.MULTILINE)
FAILURE = "Runtime policy source verification failed"


class PolicySourceError(RuntimeError):
    """A fixed failure without source contents or caller arguments."""


def _git(root, *arguments):
    try:
        return subprocess.run(
            ["git", "--no-replace-objects", "-C", str(root), *arguments],
            check=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=30,
        ).stdout
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
        raise PolicySourceError(FAILURE) from None


def _without_pin(contents):
    matches = list(PIN.finditer(contents))
    if len(matches) != 1:
        raise PolicySourceError(FAILURE)
    match = matches[0]
    start, end = match.span(1)
    # Normalize only the SHA bytes, preserving whitespace, comments, line
    # endings and every other byte of both committed workflow versions.
    normalized = contents[:start] + b"<POLICY-SHA>" + contents[end:]
    return match.group(1).decode("ascii"), normalized


def _extract_run_body(step):
    matches = list(RUN_BLOCK.finditer(step))
    if len(matches) != 1:
        raise PolicySourceError(FAILURE)
    body = matches[0].group(1)
    if b"${{" in body:
        raise PolicySourceError(FAILURE)
    return body


def _verify_self_bound(contents):
    """Fail closed unless the workflow strictly self-binds policy/ to job.workflow_sha."""
    if b"github.workflow_sha" in contents:
        raise PolicySourceError(FAILURE)
    if (
        len(SELF_BOUND_REF.findall(contents)) != 1
        or len(POLICY_REPO_LINE.findall(contents)) != 1
        or len(POLICY_PATH_LINE.findall(contents)) != 1
    ):
        raise PolicySourceError(FAILURE)
    marker = b"\n    steps:\n"
    if contents.count(marker) != 1:
        raise PolicySourceError(FAILURE)
    steps_section = contents.split(marker, 1)[1]
    steps = [chunk for chunk in STEP_SPLIT.split(steps_section) if chunk.startswith(b"      - ")]

    id_indices = [i for i, step in enumerate(steps) if b"\n        id: policy_identity\n" in step]
    checkout_indices = [i for i, step in enumerate(steps) if POLICY_PATH_LINE.search(step)]
    if len(id_indices) != 1 or len(checkout_indices) != 1:
        raise PolicySourceError(FAILURE)
    idx_id, idx_checkout = id_indices[0], checkout_indices[0]
    idx_verify = idx_checkout + 1
    if not (idx_id < idx_checkout and idx_verify < len(steps)):
        raise PolicySourceError(FAILURE)

    identity_step = steps[idx_id]
    checkout_step = steps[idx_checkout]
    verify_step = steps[idx_verify]

    for step in (identity_step, checkout_step, verify_step):
        if b"continue-on-error" in step or b"\n        if:" in step:
            raise PolicySourceError(FAILURE)

    # 1. Pre-checkout identity step binds and validates all four job.workflow_* fields.
    for required_env in (
        b"          WORKFLOW_REPOSITORY: ${{ job.workflow_repository }}\n",
        b"          WORKFLOW_FILE_PATH: ${{ job.workflow_file_path }}\n",
        b"          WORKFLOW_SHA: ${{ job.workflow_sha }}\n",
        b"          WORKFLOW_REF: ${{ job.workflow_ref }}\n",
    ):
        if required_env not in identity_step:
            raise PolicySourceError(FAILURE)
    identity_run = _extract_run_body(identity_step)
    for token in (
        CENTRAL_REPOSITORY,
        WORKFLOW.encode("ascii"),
        b"^[0-9a-f]{40}$",
        b"$WORKFLOW_REPOSITORY",
        b"$WORKFLOW_FILE_PATH",
        b"$WORKFLOW_SHA",
        b"$WORKFLOW_REF",
        b"$GITHUB_OUTPUT",
    ):
        if token not in identity_run:
            raise PolicySourceError(FAILURE)

    # 2. Policy checkout pins action SHA, central repository, self-bound ref, and no creds/submodules.
    if (
        len(ANY_REF_LINE.findall(checkout_step)) != 1
        or not CHECKOUT_USES_LINE.search(checkout_step)
        or not POLICY_REPO_LINE.search(checkout_step)
        or not SELF_BOUND_REF.search(checkout_step)
        or b"\n          persist-credentials: false\n" not in checkout_step
        or b"\n          submodules: false\n" not in checkout_step
    ):
        raise PolicySourceError(FAILURE)

    # 3. Post-checkout verification confirms policy HEAD without git replace objects.
    if b"          POLICY_SHA: ${{ steps.policy_identity.outputs.sha }}\n" not in verify_step:
        raise PolicySourceError(FAILURE)
    verify_run = _extract_run_body(verify_step)
    for token in (
        b"^[0-9a-f]{40}$",
        b"git --no-replace-objects -C policy rev-parse",
        b"$POLICY_SHA",
    ):
        if token not in verify_run:
            raise PolicySourceError(FAILURE)


def select_policy(root):
    """Return the immutable policy commit SHA after fail-closed verification."""
    if _git(root, "status", "--porcelain", "--untracked-files=all"):
        raise PolicySourceError(FAILURE)
    head_sha = _git(root, "rev-parse", "--verify", "HEAD^{commit}").decode("ascii").strip()
    if not SHA.fullmatch(head_sha):
        raise PolicySourceError(FAILURE)
    head_bytes = _git(root, "show", "HEAD:" + WORKFLOW)

    pin_matches = list(PIN.finditer(head_bytes))
    if not pin_matches:
        _verify_self_bound(head_bytes)
        return head_sha

    if SELF_BOUND_REF.search(head_bytes):
        raise PolicySourceError(FAILURE)
    pin, head_workflow = _without_pin(head_bytes)
    _git(root, "merge-base", "--is-ancestor", pin, "HEAD")
    changed = set(_git(root, "diff", "--name-only", "-z", pin, "HEAD", "--").split(b"\0"))
    if changed - {b"", WORKFLOW.encode("ascii")}:
        raise PolicySourceError(FAILURE)
    _, source_workflow = _without_pin(_git(root, "show", pin + ":" + WORKFLOW))
    if source_workflow != head_workflow:
        raise PolicySourceError(FAILURE)
    return pin


def main(argv=None):
    try:
        arguments = sys.argv[1:] if argv is None else argv
        if len(arguments) != 3:
            raise PolicySourceError(FAILURE)
        root, temporary, output = map(Path, arguments)
        root = root.resolve(strict=True)
        temporary = temporary.resolve(strict=True)
        pin = select_policy(root)
        policy = temporary / "offline-qualified-policy"
        _git(root, "worktree", "add", "--detach", str(policy), pin)
        actual = _git(policy, "rev-parse", "--verify", "HEAD^{commit}").decode("ascii").strip()
        if actual != pin:
            raise PolicySourceError(FAILURE)
        with output.open("a", encoding="utf-8") as stream:
            stream.write(f"path={policy}\nsha={pin}\n")
    except (PolicySourceError, OSError):
        print(FAILURE, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
