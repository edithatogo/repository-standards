# Conflict controller policy prerequisite — 29 December 2026

This is the policy-producer receiving prerequisite for the existing F03/F06
conflict-controller increment in
[PR #759](https://github.com/edithatogo/repository-standards/pull/759).
It refreshes four exact-source reviewed findings after a source-file change.
The producer must be received before that consumer adopts its immutable pin.
No executor, writer or estate-service acceptance follows from this record.

## Candidate evidence

The current consumer head is
`8f8bc1e7c9cb1dd8cfcd340cce041a4e3881ede1`, with tree
`fff844b6f3681e319841d6f2e5ac0d97b169bacc`. The local qualification commit
`ee800a4bab461ab065afe27ffd504ea410f5b496` has that same tree.

The consumer's hosted
[native policy gate](https://github.com/edithatogo/repository-standards/actions/runs/52465691456/job/162305005683)
ran 4,634 tests: 4,509 passed and 125 skipped, with no failures,
errors, crashes or timeouts. Total reported duration was 94.93 seconds.
This hosted result is separate from the earlier retained local
full-suite failures; it does not erase or reclassify those observations.

At the recorded readback, the consumer's other checks were green except
[Enrolled Python security](https://github.com/edithatogo/repository-standards/actions/runs/52465691378/job/162305006082).
That check rejected four previously reviewed Git SHA-1 object-identity findings
because the containing source file changed. Its exact-source binding correctly
requires renewed admission even though those expressions are unchanged.

## Review and bounded catalogue refresh

Independent read-only review compared the complete `NoRedirect`, `API` and
`QueueStore` implementations with base
`2507ec6f847e2bcc9f5dc44159b15a47c08c90c5`. Those implementations, including
the four object-identity expressions, are byte-identical. The review covers
their containing code and use, rather than merely retaining an old location
or suppressing a rule by name. The enclosing file's new identity still needs
the fresh native finding bindings.

A fresh native scan of the exact consumer tree scanned all 680 selected Python
files, with no skipped files or analysis errors. It retained 150 observations:
97 WARN/ERROR and 53 INFO. The existing matcher admitted 93 of the blocking
observations and left four catalogue entries inactive. The native finding
hashes in the new scan were checked independently before the four replacements
were prepared.

The producer change is limited to:

- `profiles/opengrep-frozen-admissions.json`: replace those four root-consumer
  entries and update that consumer's `review_source`; retain the other 93 root
  entries and the separate `.github` consumer record.
- `profiles/security-scanners.json`: bind the updated catalogue SHA-256
  `43c6e7bd33b952545a1f595cd1dcc03997c93f38d4488c4be053596fa869fb69`.

The scanner engine, rule manifest, matching contract, blocking threshold and
enforcement controls are unchanged. The producer retains the existing
enforcement source/pin on its own main-based branch, so its checks cannot
substitute an unreceived version of this catalogue for the admitted producer.

## Native enforcement evidence

The actual CLI was rerun with the proposed producer against the consumer tree
above. It exited successfully with blocking policy verdict `pass`, all 97
reviewed observations admitted and zero inactive catalogue entries. All 150
native observations remain in the evidence; no finding was deleted to obtain
the passing result. Coverage remained 680 selected, 680 scanned and zero
skipped files.

Elapsed time was 22.063 seconds. Peak child RSS was 283,520 KiB, measured as
the maximum single child rather than aggregate job memory. The report identifies
OpenGrep 1.33.1, engine SHA-256
`46e8133cc490f9f50518061590ce2f6be5a08afaeda034471c0ceda4b3899808`
and effective rules SHA-256
`64ab088103a24deb89687fbff1a8507aca3dd4224bc17fe5c8d5f6d91792faa8`.

The integrator retains the original native scan and receipt under
`.venv/pr759-native-opengrep.json` and
`.venv/pr759-native-opengrep-receipt.json` in the consumer checkout. The fresh
producer/consumer CLI reports, SARIF and metrics are retained in
`conflict-policy-native/new-producer-current-consumer` in the parent workspace.
These are local qualification records; hosted producer and consumer receiving
evidence remains necessary.

## Producer validation checkpoint

Required local full discovery ran 4,614 tests in 301.816 seconds: 4,486
passed, 125 skipped, two failures and one error. The three failing cases are
the existing DLP socket tests already diagnosed in the consumer checkout:
this executor denies ordinary Unix-socket creation with `EPERM`. The complete
log is retained as `.venv/conflict-policy-full-validation.log`; this is not a
passing full-suite receipt. Hosted producer receiving must supply its own
complete result.

All 13 focused admission-contract tests passed. Changed-file preflight passed
for the three-file producer package: 17 integrity checks, four Conductor
checks and four compile/diff checks. Strict normalized-report validation and
canonical SARIF comparison passed for the native pairing above. Independent
read-only review accepted the exact policy-data change and this receiving
boundary. The displayed automatic paid-review controls were re-observed
unchanged before publication; no review or protection setting was modified.

## Required receiving sequence

1. Independently review and receive this main-based policy-producer candidate
   through its normal checks. Its PR number and receiving commit are pending
   at this record's preparation.
2. Update #759 to the exact received immutable producer pin, including its
   corresponding test pin, and rerun the normal consumer checks.
3. Receive #759 only after the updated candidate satisfies those checks and
   ordinary protected integration requirements.

This separation preserves the existing producer-before-consumer boundary.
The successful native pairing is not hosted receiving, and the consumer's
passing full suite does not waive its failed security check. The existing
F03/F06 model admission, durable claim, consumer verification, commissioned
writer and estate-deployment gates remain open.
