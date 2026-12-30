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
