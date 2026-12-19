# System One consume-once trial ledger — 6 December 2026

Refs #192, #331, #332, #334, #336 and #337. D05 synthetic reservation
increment of the [System One frontier extension](systemone-frontier-20261206.md).
Parent #337 at 525d83096319618ab3375e1fb9a83b85790cd383. D01 #331 merged
at ed45d08cb9b36b36a99fcde3f6b2a3c8394a270a after exact-head review and ten
successful checks; D02 receiving review/checks independent. F03 #330
recovery schema is already in this stack; no overlap with active #333/#335
or #320 paths and no changes to native reservation/recovery code.

## Implemented synthetic reservation extension

- Use the caller's existing private F03 SQLite database only (read/write
  existing file, expected native table-column inventory, same SQLite
  BEGIN IMMEDIATE transaction). Two namespaced trial tables; no additional
  database, writer, scheduler, network client or credential handling.
  Native reservation and recovery tables remain unchanged.
- Recompute D05 fixed campaign and require the independently retained
  manifest digest. Require a common spend-receipt digest for selected models;
  uniquely bind that claimed allocation to one immutable campaign and cap
  in this database. Different IDs, caps or manifest cannot recycle it.
- Persist exact ordered operation keys and reserved amounts. Consume the
  fixture slot atomically once before hypothetical execution. Reopen and
  revalidate inventory, clock, current evidence shape and ceiling. A
  comparator must follow a valid preferred observation and valid preceding
  selected operations; not a fallback. Replays, concurrent claimants,
  missing operations and stale evidence hold. No actual send.
- Persist one sanitized outcome digest after consume, with terminal valid
  or held status. Invalid, missing, unavailable, wrong fixture answers
  and over-cap observations cannot unlock a comparator. A crash after
  consume leaves an unresolved attempted slot; no retry, reset or refund.
  Preserve entire allocation, no authenticated actual billing.
- Synthetic caller assertions and hashes are not evidence authentication.
  Trust the private, exclusively controlled, durable SQLite file; schema
  names are only a compatibility check, not attestation. Deletion, tamper,
  backup rollback, separate database copies and unauthenticated receipt
  substitution remain outside this qualification. No execution/admission/
  writer authority and no cross-database spend enforcement.

## Provider discovery

Observed 6 December: OpenRouter explicitly lists
https://openrouter.ai/liquid/d1.3-ultra/ at USD 0.042 per million input tokens
and zero output charge; Vercel lists
https://vercel.com/ai-gateway/models/liquid/d1.3-ultra .
Gateway availability is not direct Liquid API model/version/price or
retention evidence. Direct provider identity, account access, entitlement,
restricted credential and provider-enforced cap remain unverified. Paid
gateway Decisions would require a separate explicit adapter/approval;
never reuse the existing free chat fallback as paid fallback. No network
inference, paid trial, provider credentials or actual usage observed.

## Validation

Local RED: missing trial ledger module. GREEN: eight new focused tests
and all 45 staged System One methods on Python 3.13.5; compileall passed.
Tests exercise real local SQLite transactions, eight concurrent claimants,
reopened connections, duplicate allocations, stale evidence, incomplete
inventory and terminal unknown outcomes using a synthetic copy of the
native table-column contract. Full repository Python 3.15.2 policy,
actual native-ledger coexistence, independent review and receiving-main
verification remain separate. Exact source/test blobs
7aa0f019563447207ec667b36210ba3b8d140a4c and
02d1a403cdb40299d18839ab29bccc6168d1ecb9.

Next: independently authenticate approval and provider evidence using
the existing F07 attestation boundary; qualify protected storage and
non-replay against restoration, actual ledger initialization/coexistence,
separate single-call bounded transport, provider cost reconciliation and
explicit owner-approved synthetic egress. Do not turn fixture consumption
into actual dispatch authority. Keep operational admission held.

## Native coexistence qualification candidate

Added one integration test against the actual reserve/check/retire recovery
and additive record_plan APIs on the same temporary SQLite file. It verifies
native initialization and an existing recovery claim, then synthetic trial
consume/outcome, continued native exclusion and explicit retirement, a
separate additive plan and no trial reset. The initial three hosted workflows
passed at ac33e0b091c4ea295b51c1349da8bc93dcb3c994; this test-only increment
requires fresh hosted verification. The reduced local stage does not contain
the native modules, so no local execution of this additional test is claimed.
