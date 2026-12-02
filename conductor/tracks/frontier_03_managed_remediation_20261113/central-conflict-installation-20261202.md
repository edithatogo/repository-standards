# Central conflict installation — 2 December 2026

Owner: F03/F06 coordination issue [#192](https://github.com/edithatogo/repository-standards/issues/192).
Source base: `bbccb1be9b2347ca6791241730dfb099ce40cfa4`, after received PRs #267/#268.
This increment supplies an installable form of the existing offline conflict
tools. It does not create another control plane or activate the remote writer.

## Scope and contract

The installer takes an explicit local source root, full commit, new destination
and native Git path. Seven selected source/bootstrap files must match that commit;
unrelated checkout content is outside this closure. It creates six fixed payload
files under `scripts/` and a canonical bounded installation manifest. The runtime
has no extra Python package dependency. Source acquisition and trust selection
remain separate caller actions.

The launcher requires trusted CPython 3.15.2 with `-I -S -B` and an independently
retained expected manifest SHA-256. It checks exact inventory, file modes, regular
single-link files, stable bounded reads, source/blob/digest records and recorded
native executable identities. It loads the verified module bytes without a
consumer/current-directory import path and selects only the recorded Git
directory for native command lookup. The existing candidate/batch behavior,
private outputs, protected paths, budgets and independent-verification gate stay
authoritative. No hooks, automatic enrollment, fetching, model execution, writer,
global PATH edits, release publication or persistent inventory service is added.

Local hashes do not authenticate the executing bootstrap or qualify the host's
shared libraries, Python standard library or OS. Git 2.38.0 is an interface floor;
the observed test runtime is the qualified evidence. All authority remains false.
The manifest can contain a local Git path and stays private; aggregate receipts
omit local paths and source content.

Installation uses a new exclusive destination. Descriptor-relative cleanup tracks
the identities of the created directories, including failures before either
directory can be opened. It removes only those identified entries; a substituted
destination is preserved with `installation_cleanup_failed`. There is no recursive
cleanup of unknown content and no overwrite/update of an existing version.

## Qualification

Behavioral tests were written before implementation. The initial missing-module
failure is retained outside the repository. A native clean-candidate regression
then reproduced incorrect exit-status mapping before correction to the existing
`native_candidate_tree` disposition. A writable executable-directory case also
failed before its guard was added. Independent review reproduced the two early
directory-open cleanup windows; explicit fault injections now cover those and
preservation of a substituted neighbouring directory.

The focused suite exercises actual installation, real clean and conflicting Git
proposals, the existing independent two-store oracle, mixed hold accounting,
repeat-output refusal, unchanged refs and private receipts. Hostile `PYTHONPATH`,
`PYTHONHOME`, cwd modules, `sitecustomize` and a fake ambient Git cannot replace the
selected code or executable. Other cases refuse wrong source, malformed/oversized
manifests, duplicate/unknown fields, true authority, payload substitution, extra
files, links, unsupported runtime, changed executable identity, unsafe outputs,
existing destinations and source-free diagnostic violations.

The existing qualification workflow runs this suite and invokes the composed
canary with `--installed-form`. All 18 independent checks are retained: six batch
checks exercise three installed launcher invocations, including expected held/
repeated cases; the other 12 local repair/CAS/rollback checks retain their direct
primitive calls.
The receipt records the exact source closure, installation digest, runtime binary
hashes/versions and cleanup. Installer, launcher, bounded-process helper and new
oracle tests are included in source binding. The workflow remains read-only,
uses its existing triggers and does not acquire user repository objects.

Local CPython 3.15.2 / Git 2.56.1 qualification passed all 20 focused tests in
3.583 seconds. The canonical full suite ran 1,301 tests in 32.467 seconds:
1,259 passed, 39 existing capability skips, two failures and one error. All three
non-passing cases are the unchanged Unix-socket contract tests; an independent
isolated socket-creation probe returned `PermissionError`/errno 1. Their source
files match the original base and no test or skip rule was weakened. Four
evidence/schema acceptance tests and whitespace validation passed. Fresh hosted
full-suite results must qualify these socket cases.

The focused log SHA-256 is
`8e4e4fcae219566624a8c1866b73470f74d42069e965da0898bc387935fde418`;
the full log SHA-256 is
`fa8f2bc8397aa88b9ab651e5fe4b0f7554f30ea7d46756971c612ee177d29df3`.
Initial missing-module, clean-native-exit, installed-canary, runtime-directory and
early-open-cleanup RED logs are preserved in the local integration handoff.

Record the exact source commit, final independent review, source-bound installed
canary and hosted/receiving receipts in the integration handoff. Source reception
is not workstation installation or remote pilot acceptance. A composite
integration head must qualify its own bytes.

## Remaining ownership boundaries

The native load-only model acceptance from PR #267 is already received; this
model-free installation does not replay it or admit inference. #24 still owns
actual scoped App transactions, F01/F02 prerequisites, non-overwrite/protection
canaries and rollback. The opt-in `standards_check` pilot follows those receipts.
#69's private persistence/coverage and F05 release distribution remain in their
existing lanes. Mandatory human approvals remain zero.

See the [operational guide](../../../docs/merge-conflict-workflow.md#pinned-local-installation)
for commands, limits and trust boundaries.
