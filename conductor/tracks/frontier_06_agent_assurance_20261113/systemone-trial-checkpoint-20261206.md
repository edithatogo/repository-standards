# System One protected-storage checkpoint rehearsal — 6 December 2026

Refs #192/#337/#338/#339. D05/F03/F07 increment, stacked on #339
a2150240c02b4b5a7cddfc4fe60886c45fab6c69. #337 merged after exact-head
independent review and ten passing checks at
0ed1d514d58a9a1134238b0564f87ab355f31b14; #338 received its unchanged
tree onto main and is awaiting final exact-head review. Do not modify
the existing F03 recovery, reservation, or dispatch implementation.

## Rehearsal

- Open only the existing SQLite store in read-only mode, disable trusted
  schema, use a single logical snapshot, check native and trial table
  shape, and bound rows and SQLite value sizes. No initialization or
  native-table writes; no reliance on a physical file digest that could
  exclude WAL state.
- Validate complete trial campaign and operation inventory, unique
  spend allocations and operation keys, preferred-model order, per-campaign
  budget and phase chronology. Include all trial rows in a canonical
  inventory digest; unrelated native table rows do not affect it.
- Bind supplied ledger identity, sequence, predecessor and capture clock
  into canonical checkpoint bytes. Compare the existing ledger only to
  an independently retained expected checkpoint digest and context.
  Detect a restored pre-consume or pre-outcome database and removal of
  another campaign; missing database and mismatched context hold.
- Equality with a supplied anchor is not verification of its latest
  status, physical storage identity, or authority to issue a request.
  The caller must retain and authenticate the latest anchor outside the
  ledger's rollback domain. The sequence and predecessor are claims,
  not a verified monotonic history. Identical clones, rollback of both
  anchor and database, malicious regeneration, and a write after a
  read-only check are not prevented. No production guard or provider
  dispatch path is connected. No new signer, storage service or writer.

## Verification

Local RED missing module then six focused GREEN tests; all 60 staged
methods and compileall passed on Python 3.13.5. Source/test blob
identities fc55dc0790843dd076110f2644360eaaaed81901 and
0c5177888a561b0262085fbf7b390bc177fd1937. Test fixtures use real local
SQLite backups and restoration comparisons. Local subset excludes native
coexistence integration and genuine F07 attestation. Full hosted policy,
independent review and receiving-main qualification remain mandatory.

Next: independently provision/authenticate a monotonic anchor and
prove pre-dispatch anchoring, recovery and exclusive dispatch ownership;
bind verified receipt and storage context to a single explicit synthetic
transport. Direct provider terms, restricted credential, enforced cost
cap and owner approval remain unverified. No inference or spend.
