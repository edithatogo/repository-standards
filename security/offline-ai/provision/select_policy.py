"""Select an immutable policy from self-bound workflow identity or an ancestor pin."""
from __future__ import annotations

from pathlib import Path
import re
import subprocess
import sys


WORKFLOW = ".github/workflows/reusable-ai-sec-pipeline.yml"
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
POLICY_PATH_LINE = re.compile(rb"^          path:\s*['\"]?policy['\"]?\b", re.MULTILINE)
POLICY_IDENTITY_ID_LINE = re.compile(rb"^        id:\s*['\"]?policy_identity['\"]?\b", re.MULTILINE)
STEP_SPLIT = re.compile(rb"(?=^      - )", re.MULTILINE)

EXPECTED_IDENTITY_STEP = (
    b"      - name: Verify immutable central policy identity\n"
    b"        id: policy_identity\n"
    b"        shell: bash\n"
    b"        env:\n"
    b"          WORKFLOW_REPOSITORY: ${{ job.workflow_repository }}\n"
    b"          WORKFLOW_FILE_PATH: ${{ job.workflow_file_path }}\n"
    b"          WORKFLOW_SHA: ${{ job.workflow_sha }}\n"
    b"          WORKFLOW_REF: ${{ job.workflow_ref }}\n"
    b"        run: |\n"
    b"          set -euo pipefail\n"
    b"          LC_ALL=C\n"
    b"          expected_repo=edithatogo/repository-standards\n"
    b"          expected_file=.github/workflows/reusable-ai-sec-pipeline.yml\n"
    b'          expected_path="${expected_repo}/${expected_file}"\n'
    b'          [[ "$WORKFLOW_REPOSITORY" = "$expected_repo" ]] || exit 2\n'
    b'          [[ "$WORKFLOW_FILE_PATH" = "$expected_file" ]] || exit 2\n'
    b'          [[ "${#WORKFLOW_SHA}" -eq 40 && "$WORKFLOW_SHA" =~ ^[0-9a-f]{40}$ ]] || exit 2\n'
    b'          case "$WORKFLOW_REF" in\n'
    b'            "${expected_path}@${WORKFLOW_SHA}"|"${expected_path}@"|"${expected_path}") ;;\n'
    b"            *) exit 2 ;;\n"
    b"          esac\n"
    b"          printf 'sha=%s\\n' \"$WORKFLOW_SHA\" >> \"$GITHUB_OUTPUT\"\n"
)

EXPECTED_CHECKOUT_STEP = re.compile(
    rb"\A"
    rb"      - name: Checkout central security policy without credentials\n"
    rb"        uses: actions/checkout@[0-9a-f]{40}(?: #[^\n]*)?\n"
    rb"        with:\n"
    rb"          repository: edithatogo/repository-standards\n"
    rb"          # Immutable snapshot self-bound to the caller's pinned 40-hex reusable workflow SHA\.\n"
    rb"          ref: \$\{\{ steps\.policy_identity\.outputs\.sha \}\}\n"
    rb"          persist-credentials: false\n"
    rb"          submodules: false\n"
    rb"          path: policy\n"
    rb"\Z"
)

EXPECTED_VERIFY_STEP = (
    b"      - name: Verify checked-out policy identity\n"
    b"        shell: bash\n"
    b"        env:\n"
    b"          POLICY_SHA: ${{ steps.policy_identity.outputs.sha }}\n"
    b"        run: |\n"
    b"          set -euo pipefail\n"
    b"          LC_ALL=C\n"
    b'          [[ "${#POLICY_SHA}" -eq 40 && "$POLICY_SHA" =~ ^[0-9a-f]{40}$ ]] || exit 2\n'
    b'          test "$(git --no-replace-objects -C policy rev-parse --verify \'HEAD^{commit}\')" = "$POLICY_SHA"\n'
    b'          test -z "$(git --no-replace-objects -C policy status --porcelain --untracked-files=all)"\n'
)

EXPECTED_CONTAINER_PREAMBLE = (
    b"        run: |\n"
    b"          set -euo pipefail\n"
    b"          LC_ALL=C\n"
    b'          [[ "${#POLICY_SHA}" -eq 40 && "$POLICY_SHA" =~ ^[0-9a-f]{40}$ ]] || exit 2\n'
    b'          test "$(git --no-replace-objects -C policy rev-parse --verify \'HEAD^{commit}\')" = "$POLICY_SHA"\n'
)

FAILURE = "Runtime policy source verification failed"


class PolicySourceError(Exception):
    """Raised when the committed runtime policy identity cannot be verified."""


def _git(root, *args):
    result = subprocess.run(
        ["git", "--no-replace-objects", "-C", str(root), *args],
        capture_output=True,
        check=False,
        timeout=30,
    )
    if result.returncode != 0:
        raise PolicySourceError(FAILURE)
    return result.stdout


def _without_pin(contents):
    matches = list(PIN.finditer(contents))
    if len(matches) != 1:
        raise PolicySourceError(FAILURE)
    match = matches[0]
    normalized = contents[: match.start(1)] + b"<POLICY_SHA>" + contents[match.end(1) :]
    return match.group(1).decode("ascii"), normalized


def _verify_self_bound(contents):
    """Fail closed unless the workflow matches the accepted self-bound implementation."""
    if b"github.workflow_sha" in contents:
        raise PolicySourceError(FAILURE)
    if (
        len(SELF_BOUND_REF.findall(contents)) != 1
        or len(POLICY_REPO_LINE.findall(contents)) != 1
        or len(POLICY_PATH_LINE.findall(contents)) != 1
        or len(POLICY_IDENTITY_ID_LINE.findall(contents)) != 1
    ):
        raise PolicySourceError(FAILURE)
    marker = b"\n    steps:\n"
    if contents.count(marker) != 1:
        raise PolicySourceError(FAILURE)
    steps_section = contents.split(marker, 1)[1]
    steps = [chunk for chunk in STEP_SPLIT.split(steps_section) if chunk.startswith(b"      - ")]

    id_indices = [i for i, step in enumerate(steps) if POLICY_IDENTITY_ID_LINE.search(step)]
    checkout_indices = [i for i, step in enumerate(steps) if POLICY_PATH_LINE.search(step)]
    container_indices = [
        i
        for i, step in enumerate(steps)
        if step.startswith(b"      - name: Run 4 layers in a network-disabled container\n")
    ]
    if len(id_indices) != 1 or len(checkout_indices) != 1 or len(container_indices) != 1:
        raise PolicySourceError(FAILURE)
    idx_id, idx_checkout, idx_container = id_indices[0], checkout_indices[0], container_indices[0]
    idx_verify = idx_checkout + 1
    if not (idx_id < idx_checkout and idx_verify < idx_container < len(steps)):
        raise PolicySourceError(FAILURE)

    if steps[idx_id] != EXPECTED_IDENTITY_STEP:
        raise PolicySourceError(FAILURE)
    if not EXPECTED_CHECKOUT_STEP.fullmatch(steps[idx_checkout]):
        raise PolicySourceError(FAILURE)
    if steps[idx_verify] != EXPECTED_VERIFY_STEP:
        raise PolicySourceError(FAILURE)

    container_step = steps[idx_container]
    if (
        b"continue-on-error" in container_step
        or b"\n        if:" in container_step
        or b"\n          POLICY_SHA: ${{ steps.policy_identity.outputs.sha }}\n" not in container_step
        or EXPECTED_CONTAINER_PREAMBLE not in container_step
    ):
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
    _, pinned_workflow = _without_pin(_git(root, "show", pin + ":" + WORKFLOW))
    if head_workflow != pinned_workflow:
        raise PolicySourceError(FAILURE)
    return pin


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 3:
        print(FAILURE, file=sys.stderr)
        return 2
    root, temporary, output = (Path(item) for item in args)
    try:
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
