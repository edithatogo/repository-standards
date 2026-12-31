# Conflict resource metadata: exact nonsecret review

## Original finding and source role

[PR #848](https://github.com/edithatogo/repository-standards/pull/848) retained a
failed [privacy run](https://github.com/edithatogo/repository-standards/actions/runs/52860979290).
The actual tested merge was `cf7029bde4a2b8fd37670eab9066708be83358a6`, with
parents `44802870fdbf1a20bb63480c870ff7ee12c5be3e` and
`72245384f4ebb01ab1c3b586b3baf332133ae390`. Its complete tree equals the feature
tree `66aa0ab942689f2b68f2e0a0672f6b56f0d25c76`.

Gitleaks 8.30.1, through the received `ef77d78a` producer, reported two
`generic-api-key` detections at line 462 of
[`scripts/conflict_coding_native.py`](https://github.com/edithatogo/repository-standards/blob/72245384f4ebb01ab1c3b586b3baf332133ae390/scripts/conflict_coding_native.py).
They belong separately to the introducing commit and the observed test merge.
Both actual matches are an 18-byte Python keyword assignment prefix for the
`measurement_scope` dictionary field in `resource_screen`. The AST establishes
that it is syntax naming a measurement metadata field, not a field value or
authentication material. Public visibility alone is not the reason for review.
Raw matches and unredacted scanner reports are not published.

The matched-value SHA-256 is
`d6f5a4b512a16d8bd82d0c550c386f3af69bc0930fa63cb642fa71586e96f0eb`.
The complete regular-file Git blob is
`bcb31306fcfb4a1d45e8f67f049bd5b767048172`, and its SHA-256 is
`a9ba052559ea4fffa4b5e30f9156632a25bcb2d7e7a3893edfd70947782c175a`.
Native Git and immutable source bytes reproduce these identities. The original
failed hosted log remains evidence of the prior behavior.

## Smallest policy change

One exact entry binds the introducing commit, path, rule, line and matched-value
digest. One explicit complete-file copy entry uses the existing two-parent
ancestry, source preimage, regular-file mode, blob, digest and exact-match proof.
The observed test merge is accepted by that proof; no generic path, keyword or
rule is exempted. An ordinary receiving squash remains unreviewed until its
actual identity exists and is reviewed independently.

All 1,011 preceding exact entries and 569 preceding copy entries retain their
literal serialized bytes and order. The new registries occupy 752,101 and
573,379 bytes, leaving 1,563 and 61 bytes under their unchanged 736-KiB and
560-KiB limits. No capacity, detector, matcher, source-preimage limit, collector
source, consumer pin or operational gate changes.

## Behavioral and native qualification

The test-first run retained six failing assertions before the records existed.
A separate missing-canary test also failed before the workflow addition. The
focused tests bind the original source AST and full file, preserve all preceding
ordered records, and execute the pinned native scanner against the actual range.

| Exact original-range policy | Detected | Reviewed | Blocking |
| --- | ---: | ---: | ---: |
| Neither new record | 2 | 0 | 2 |
| Original identity only | 2 | 1 | 1 |
| Original identity and explicit copy | 2 | 2 | 0 |

Native tests also retain blocking for the exact source staged in a disposable
repository, a neighboring invented key, and a changed complete file in a real
two-parent Git fixture. Coordinate, matched-value, ordinary-commit, disabled
review, wrong-blob and wrong-source-digest controls remain negative.

The existing privacy canary job fetches the two immutable public source commits
and uses its installed hash-verified scanner. Its added step requires all eight
focused tests, six native observations and zero skips. It binds the actual
producer commit/tree and retains a safe summary and log even on failure. The
pre-existing canary steps and their acceptance conditions remain intact.

## Receiving boundary

Independent source review, full policy validation, original hosted canary
verification and normal protected producer receiving are still required.
Consumers retain their prior pinned behavior until they adopt the actually
received producer and run a fresh scan. The isolated native proposal replay is
not a replacement for the original failed run. This privacy decision grants no
model, task, resource-containment, executor, live agent or publication admission.

## Observed receiving squash and retained history

PR #848 was subsequently received as
`9dbde1a621b477c9a824820d1cf9095bac1db3da`, with sole parent
`ca779132aaa13c706ee470397e0da12e96fc245e` and tree
`41ce85ce6547548c3c888cc94f956eab9acd41d8`. Its final PR head was
`e933903a570b3bd8afab6977a6eddb598352bbe1`. The final-head
[privacy failure](https://github.com/edithatogo/repository-standards/actions/runs/52866770483)
remains failed; receiving alone did not satisfy this control.

The actual squash contains exactly the same complete source blob and match.
Native scanning of its actual parent-to-commit range returns one detection,
zero reviewed findings and one blocker without its own exact entry. Adding
the separately observed squash identity returns one detection, one reviewed
finding and zero blockers. The receiving commit is still refused by the
two-parent copy predicate. This adds no prospective commit or copy admission.

All preceding 1,012 exact records retain their literal serialized bytes and
order. The exact registry now contains 1,013 records and occupies 752,969 bytes,
leaving 695 bytes under its unchanged limit. The 570-entry copy registry is
unchanged at 573,379 bytes. The expanded native canary requires nine tests,
eight actual scanner observations and zero skips, including the original
unreviewed squash negative result. The initial expanded test run retained
three failures before the exact record and canary bindings were added.

The producer remains one work package, continuing PR #857's reviewed intent.
Automatic branch updates subsequently introduced the collector into that
candidate's own merge history at `3cc42bf3c42c4e80dd755e09116b48e3e1f670f6`,
followed by `9f60cd8af5c31eb0a3dc2bb582f2186285c7b580`. The unchanged pinned
consumer cannot accept that unreviewed historical occurrence. Its failures and
source identities remain retained. A clean successor starts from fresh
received main, with its exact parent and tree bound in the PR receipt, preserving every
unrelated received leaf and the same seven producer paths. This distinct
receiving-history boundary avoids a prohibited force-push and does not remove
history from main or alter the collector. The earlier PR and branch identities
remain traceable as superseded evidence.

The successor requires actual native scanning with the unchanged received
producer, independent source review and fresh applicable hosted checks.
There is no scanner, matcher, copy-predicate, capacity or consumer-pin change.
Consumers must still adopt the separately received producer before its exact
reviews affect their scans.
