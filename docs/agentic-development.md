# Development with coding agents and one maintainer

The default user of this repository is a maintainer delegating implementation to
coding agents. The [agentic profile](../profiles/agentic-solo.json) extends the
existing zero-human-approval archetype contract. Stable automated checks and
independent agent review of material changes support the maintainer's decisions.
No second person or CODEOWNERS approval is a prerequisite.

For issue-driven maintenance, use the [issue lifecycle](issue-lifecycle.md) and
its [F03 delivery package](../conductor/tracks/frontier_03_managed_remediation_20261113/issue-lifecycle-20261216.md).
This preserves one package owner, the existing writer and native receiving
evidence through assessment, bounded implementation/review and verified closure.

The [Conductor execution cycle](conductor-cycle.md) implements bounded phase/track
implementation, independent review and repair for configured isolated consumers.
It reuses work-package ownership and hands a reviewed candidate to the receiving
PR lane. Source, actual model execution and consumer enrollment are separately
recorded in its [track](../conductor/tracks/conductor_cycle_20261216/index.md).

## Working loop

1. Read `AGENTS.md`, the Conductor index and the relevant product context.
2. For material work, record scope, owned paths, acceptance criteria and any
   existing authorization in one coherent track. Reuse an open track where it
   already owns the capability. Simple corrections need proportionate evidence.
3. Implement in an isolated branch. Parallel agents may investigate and review;
   give overlapping edits one owner. Reuse existing tools and contracts.
4. Reproduce the relevant failure, fix it and run the appropriate native checks.
   Test consequential behavior, not a restatement of the implementation.
5. Review the diff and evidence independently. Receive only the reviewed head
   after applicable hosted checks pass. Then verify the receiving main branch.
6. Reconcile the track, related issue and remaining limitations. A repair loop
   must have a scope and stopping condition; it must not create new authority.

The owner's existing instruction can authorize implementation and reception.
Routine steps do not require repeated confirmation. Repository retirement,
visibility, publication and paid/provider changes need applicable authority and
their concrete acceptance evidence. A model's recommendation cannot override a
failed check or expand permissions.

## Public maintenance writes

The assigned writer can use the existing Git and GitHub tools in a
maintainer-directed session. Verify the owner, numeric repository ID, public
visibility, active non-fork status, default tip, candidate tip and open PRs.
Stop on a change. Use one candidate branch and preserve unrelated edits.
Before a PR event, including a branch update, verify that automatic code and
security reviews cannot use paid credits. Public Actions minutes do not
establish that. Keep an unsubmitted branch when review settings are unknown.

An owner can also [publish a local agent candidate](local-agentic-maintenance-standard.md#publish-a-public-candidate)
on an enrolled public repository. This uses the existing CPU runner and a
fresh branch. Review the published revision before any PR event.

| Assignment | Writer action | Receiving check |
| --- | --- | --- |
| Resolve conflicts or help merge a PR | Use Git's three-way merge on the owned candidate. Preserve both sides' intent. Leave dependency-manager branches to Renovate. | Recheck the resulting head, then use the [opt-in merge guard](automatic-pr-branch-updates.md#public-merge-sweep). |
| Quality, safety, privacy or documentation | Reproduce the failure, repair the smallest owned surface and run its native verification. | Keep independent review and required checks. Never publish sensitive evidence or replace a failure with a waiver. |
| GitHub issue | Recheck the live issue, acceptance criteria, holds and related PRs. Extend the matching package. | Use the [issue lifecycle](issue-lifecycle.md) for automated closure only after receiving verification. |
| Conductor task | Implement the selected unit and repair review findings within its paths. | In a [controlled cycle](conductor-cycle.md), the controller alone updates plan markers and commits. |

Outside the isolated worker, the integrator can push the reviewed commit to
its assigned non-default branch with a normal fast-forward. Compare the
remote SHA with the reviewed SHA before requesting reception. A changed head
needs fresh checks. Neither the session nor a label commissions an unattended
writer, a paid model or a release.

### Compare a published branch with a reviewed preview

Publishing runs the model again. A passing run can put identical text in a
different section or change an extra file. When accepting a specific preview,
compare the entire Git tree before opening the PR.

Verify the owner, repository, run and artifact digest. Stop if the default
branch has moved. In the target checkout set these variables from the reviewed
preview and the fetched branch.

- `PREVIEW_PATCH` is the absolute path to the preview artifact's `candidate.patch`.
- `PREVIEW_BASE` is the `base_sha` from that preview's `metadata.json`.
- `PUBLISHED_COMMIT` is the full SHA of the published commit.

This Bash check leaves the working tree and the real index unchanged.

```bash
(
  set -euo pipefail
  scratch=$(mktemp -d)
  trap 'rm -r -- "$scratch"' EXIT
  export GIT_INDEX_FILE="$scratch/index"
  git merge-base --is-ancestor "$PREVIEW_BASE" "$PUBLISHED_COMMIT"
  git read-tree "$PREVIEW_BASE"
  git apply --cached --binary --whitespace=error -- "$PREVIEW_PATCH"
  expected=$(git write-tree)
  actual=$(git rev-parse --verify "$PUBLISHED_COMMIT^{tree}")
  test "$expected" = "$actual"
)
```

If the check fails, stop before opening a PR. Inspect the difference and
repair the assigned branch or review a fresh preview. Rerun the repository's
checks on the final commit even when the trees match.

## Installed Conductor

The official [Conductor release](https://github.com/gemini-cli-extensions/conductor/releases/tag/conductor-v0.4.1)
is retained as an immutable submodule. Existing project context remains the
authority. The [lock](../tooling/conductor-lock.json) records the release and
commit. No copy of upstream prompts is maintained here.

```sh
git submodule update --init .repo-tools/conductor
python3.15 scripts/conductor_runtime.py check --track template_consolidation_20261212
python3.15 scripts/conductor_runtime.py status --track template_consolidation_20261212
python3.15 scripts/conductor_runtime.py prompt implement
```

The `prompt` command exposes the same pinned protocol to agents that do not run
Gemini CLI. Follow the repository's existing workflow and user authorization.
Use the local `.repo-tools/conductor/templates/` when resolving upstream setup
templates outside a native Gemini extension installation. Do not rerun setup
over established project context.

For native Gemini command discovery, install the locked CLI and link the pinned
extension from the repository root:

```sh
npm ci --prefix tooling/conductor-cli
tooling/conductor-cli/node_modules/.bin/gemini extensions link "$PWD/.repo-tools/conductor" --consent
tooling/conductor-cli/node_modules/.bin/gemini extensions list
```

The link is registered in the current user's Gemini installation and follows
this checkout; it is not an estate-wide deployment. The command set is
`/conductor:setup`, `newTrack`, `implement`, `status`, `review` and `revert`.
The extension check validates the pinned checkout, six readable command prompts,
context links and the selected track. It does not prove model quality, grant
provider credentials or perform inference.

## Current practice and tool selection

Conductor provides durable specification and task context; Git remains the
history authority. Native compiler, formatter, unit, property and contract checks
provide evidence appropriate to each language. Renovate is the single dependency
update owner; retain locks and immutable CI references, and test changed versions
in the receiving environment.

Use the [agent skill dependency standard](agent-skill-dependencies.md) for
Conductor release preparation, locally adapted skills and native APM packages.
The [skill update track](../conductor/tracks/skill_dependency_updates_20261216/index.md)
records actual implementation, consumer tests and reception.

Use the latest stable version when it is compatible and passes the actual
repository's checks. Preserve an older compatibility target when that target is
part of the product contract. A release number is evidence of freshness, not
proof of state-of-the-art performance. Claims of superiority need a relevant
comparison, including correctness, operating cost and failure behavior. No
agent model or orchestration framework is declared best by this consolidation.

Publication profiles retain author, rights, citation and submission decisions.
Readability metrics are editorial evidence; they do not establish scientific
quality or permit publication. Thesis-specific runtime belongs in its maintained
thesis repository rather than being duplicated into generic standards.
