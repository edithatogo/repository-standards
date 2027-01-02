# LIB03 static workflow runtime — 2 January 2027

## Scope and ownership

The owner directed: keep PyYAML and extract executable logic from generated
strings. This is the existing AM-WP1/2 LIB03 work package. One integrator owns
the compiler, two runtime helpers, 39 generated workflows, qualification tests
and this track's documentation. Independent reviewers remain read-only.

Baseline: `edithatogo/repository-standards`, numeric repository ID `1318044577`,
owner ID `15080672`, public/active/non-fork, main
`6c88603cdf80951e2fdf0e6cf4ccc5401901312d`. The pinned upstream templates are
`OneRose328/awesome-agentic-workflows@00f7e9d076c6b157fc0ffba75f95696094f32a2d`;
`ci-failure-fixer` is the existing repository template. Mutable readiness and
source/receiving evidence live in `metadata.json.library_replacements.LIB03`.
The implementation and authoritative protected-receiving state are linked through
[PR #907](https://github.com/edithatogo/repository-standards/pull/907); its required
checks and final readback provide the receiving evidence.

## Implementation contract

PyYAML still generates workflow structure. Prompt/config templates, trigger
selection, job permissions, action pins, inputs, concurrency, fetch depths,
model settings, conditions and step order remain compiler responsibilities.
The fixed LIB02 canary's steps and conditions are structurally identical.

`scripts/agent_workflow_runtime.sh` owns install, prepare, run, stop and publish.
`scripts/agent_workflow_data.py` owns the extracted Python programs for context,
bounded labels/reviewers/milestones and signing request data. All operations
remain compatible with ordinary Python 3.12 runners. YAML hydration uses the
existing pinned venv; stdlib-only operations retain system `python3`. The
PyYAML dependency and hashed local-agent lock are unchanged.

Generated wrappers pass quoted, explicit role parameters and verify both
helpers against workflow-literal SHA-256 values before execution. Installation
requires regular, unlinked source files, creates a fresh snapshot directory,
copies the helpers with read-only modes and verifies the resulting files.
Later steps verify the snapshot and locate the Python helper beside the Bash
helper. This preserves the reviewed helper source across conflict checkout and
editable agent work. It retains the same-user runner assumptions; the venv,
external binaries, mutable config and existing frozen runtime retain their
existing trust contracts. Cleanup with no PID does not depend on installation.

Preparation retains bounded AGENTS/skills/comments/reviews hydration, valid
target checks, automatic/manual gates, scan fallbacks, task summaries and
conflict outputs. Publication retains summary/no-report/dry-run behavior,
stable markers and targets, existing-target reuse, selection limits, the diff
guard before ordinary writes and the distinct conflict base/branch path.
Model execution strips the same ten named credential variables.

## Baseline reconciliation and review corrections

Recompiling the exact pinned templates reproduced **39/39 configurations** and
**36/39 workflows** before this change. Three committed dependency workflows
appended the bounded `deterministic_scan` summary to the task while the old
compiler omitted it. The static runtime preserves that committed behavior for
all three and Setup Validator. All 39 workflows now have exact regeneration
fixtures sourced from those template inputs and existing explicit overrides.

The old optional signing code subjected GraphQL variables to Bash expansion.
The extracted publisher passes the create-ref query literally and builds the
commit request using `json.dumps`, retaining expected-head OIDs and additions/
deletions. Hermetic tests cover both existing and missing remote refs. This
qualifies request construction; live signing acceptance remains a separate gate.

Independent review identified two extraction regressions and they were fixed:
data arguments now follow `--`, preserving leading-dash conflict filenames;
only exact recognized capability keys enter the delimiter-based transport, so
unknown keys remain inert. Replay tests assert one creation followed by one
update, including absence of duplicate creation.

## Measured source change

Counts compare the received baseline with this implementation; these are source
metrics rather than runtime cost or effectiveness measurements.

| Surface | Before | After |
| --- | ---: | ---: |
| Compiler source lines | 1,431 | 1,021 |
| Static Bash runtime lines | 0 | 340 |
| Static Python data-helper lines | 0 | 269 |
| Combined production compiler/helper lines | 1,431 | 1,630 |
| Generated workflow lines across 39 roles | 9,702 | 5,927 |
| Executable `run` lines in the five ordinary steps | 5,179 | 1,365 |

The custom algorithms have moved to directly testable, linted source. Total
production compiler/helper lines increase by 199 because source continuity,
explicit dispatch and readable static formatting are now visible. Generated
workflow duplication falls by 3,775 lines. No dependency, template engine or
additional workflow DSL is introduced.

## Qualification and remaining gates

Qualification covers whole-fleet deterministic generation and structure,
context/gate fixtures, no-report/dry-run/no-change behavior, comment/issue
replay, bounded label/reviewer/milestone selection, ordinary unsigned/signed
request paths, conflict handling, credential stripping and staged source
identity. Static Bash and all generated shell bodies receive `bash -n`;
the new shell helper also enters the existing ShellCheck gate. Actionlint
retains its current `-shellcheck=` setting. Full policy, native enforcement,
independent source review and protected receiving evidence are recorded in
metadata as observed. Failed or unavailable attempts remain explicit.

The frozen scheduled runtime/admission prerequisite files and LIB02 canary
helper/tests remain byte-identical. LIB02's recorded historical source hashes
remain historical; LIB03 records its changed source independently. This change
does not migrate an ordinary publisher to `create-pull-request`.

Reusable callers already expect repository-local actions, runtime, configs and
the dependency lock; the two helpers add required assets to that existing
delivery contract. Complete pinned tooling delivery and one qualified public
consumer remain open under AM-WP3. Fresh correct 4B/9B agent repairs, dedicated
App commissioning, unattended checks, the action's admitted-head concurrency
decision and measured comparative/frontier acceptance also remain independent.

Rollback restores the compiler, helpers and generated workflows together through
ordinary protected receiving. Preserve historical qualification and failure
evidence, and regenerate all affected workflows whenever helper bytes change.
