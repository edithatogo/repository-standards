# F03 — disposable native Git transaction and rollback controls

Refs #192 and #24. Extend the existing F03 deterministic baseline without
changing production code, the writer, policy or activation controls. This
is a test-only increment, not a second control plane. The existing
scripts/integration_baseline.py remains byte-identical.

The eight new native tests create temporary, bare SHA-1 repositories
with fixed synthetic text and fixture commit identities, empty templates,
a scrubbed environment, no remote or credentials, and bounded Git
subprocesses. Reuse merge_preview for non-conflicting and conflicting
branches. Demonstrate actual two-ref native transaction semantics:
verify the expected base and compare the expected feature head before
updating only the temporary feature ref. Check both input changes and
parent order survive the update. Stale base, locked base, stale head,
repeated stale apply and actual conflicts leave refs unchanged. For an
additive synthetic candidate, a compensating child commit removes only
the new file, retaining both original branch changes and history; stale
compensation is refused when another feature commit exists.

Local Git 2.47.3 / Python 3.13.5: eight focused methods passed. As
negative controls, two test-only mutated copies were executed:
omitting base verification caused both stale-base and locked-base
tests to fail; omitting the expected-head operand caused all three
stale-feature/replay/stale-compensation tests to fail. Both mutant
runs exited 1. The unmodified eight tests then passed again;
compileall passed. Test blob 3400237305ca4ff11f31bb969ba0b00195c42a35;
existing baseline blob 125d8a65b105e2cac86c3b6c22161ea6f4da8bb0.
No full local policy suite: direct GitHub network access and the
qualified Python 3.15.2 runtime are unavailable in the current
workspace. Require full hosted policy, current exact-head independent
review, applicable checks and receiving-main verification.

Native local update-ref transactions are not proof that GitHub
offers an atomic two-ref API, nor that a caller is authorized to
write or permitted to update a protected branch. No executable
writer, remote push, App permission, live conflict replay, actual
CI retry, native GitHub merge/revert canary, production idempotency
or rollout is qualified. F01/F02 and actual App scope, stale
base/required-check enforcement, denial, recovery and rollback
on a separately authorized disposable remote canary remain required.
Do not repurpose the fixture as a live writer. #196's distinct
security review and #202's submitted independent approval remain
held; no new inference experiment or gate weakening.
