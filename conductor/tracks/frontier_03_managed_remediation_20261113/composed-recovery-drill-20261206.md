# Composed writer-disabled recovery drill — 6 December 2026

Refs #192, #24, #311, #325, #328, #329, #330. Stack on #330 until serial
receiving. A minimal synthetic composition of the existing observation, health,
retained-installation verifier and remediation ledger, not a scheduler or
alternate writer. No provider client, credential, network, model, release,
external host or executable recovery authority.

Three ordered fresh synthetic observations bind the same current repository,
workflow/ref/revision, workflow source hash, policy and event. Confirm the
same startup_failure with the first two using the existing health classifier.
Verify the existing retained package using its externally supplied fixture
catalogue and qualification bytes and the same expected policy. Independently
reobserve after verification; an altered run/attempt, disablement, unavailable
provider or drift holds. Repeat package integrity verification to refuse
corruption during final readback. The local advisory reservation is obtained
only after these conditions pass. This is not atomic across filesystem,
provider and ledger and must not be used as a remote transaction gate.

A stable fixture fingerprint binds the exact failed run and selected package,
catalogue, runtime and qualification identities; it intentionally omits
observation timestamps so repeated unchanged evidence deduplicates. It is
not an authenticated observation transcript. Changed evidence cannot reset
an existing operation. The repository-wide claim uses the existing local
SQLite operation key/fence; role claims, retirement and receipts are synthetic
and no execution follows. Explicit verified fixture retirement and a new
revision permit a greater fence; this proves successive advisory generations,
not real recursive repair. Concurrent roles contend in the same database.
An abrupt child process exit after durable commit tests replay on a new
invocation; this does not qualify an interruption during provider mutation or
distributed failure. All authority and authentication fields remain false.

Test-only head 7e5a1483eef1bea4079ec128c4d24c092d27ac71 reproduced the missing
module in [hosted RED](https://github.com/edithatogo/repository-standards/actions/runs/47604674512/job/145940476304):
1,720 tests, one intended import error, 39 existing skips. Fresh full
qualification and independent review required; receive #330 first and
requalify after retargeting. Actual independently authenticated provider
acquisition, trusted retained storage/runtime closure, distributed arbitration,
#24 remote transaction, real recovery and separate hosting remain held.
