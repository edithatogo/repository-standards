# F01 bounded private lifecycle lineage probe — 6 December 2026

Refs #16, #22, #24 and existing F01/F02/F03 ownership. No new track, collector
scheduler, credentials, writer, public private-data artifact or policy activation.

## Receiving evidence and credential checkpoint

The F02 preview #356 merged normally at
`c7b12a8ffbbba167188d543daf16968656f4c4ed`; its receiving tree exactly matches
the tested tree `49db849612126990bd4bf1b31324fca8ffef72b7`. The hosted
[policy gate](https://github.com/edithatogo/repository-standards/actions/runs/47640756335/job/146054360980)
ran 1,944 tests, 1,905 passed, 39 existing capability skips, all 12 preview
tests passed on Python 3.15.2. Five observed receiving-main runs passed:
[conflict reconciliation](https://github.com/edithatogo/repository-standards/actions/runs/47641160713),
[integration plan](https://github.com/edithatogo/repository-standards/actions/runs/47641160653),
[privacy](https://github.com/edithatogo/repository-standards/actions/runs/47641160686),
[security lint](https://github.com/edithatogo/repository-standards/actions/runs/47641160639),
[Scorecard](https://github.com/edithatogo/repository-standards/actions/runs/47641160680).
This receives the offline preview, not operational admission. Separate automated
oracle: 1,024 synthetic cases passed on the reconstructed local fixture harness;
no independent human or agent approval is asserted.

The latest inspected [scheduled F01 run](https://github.com/edithatogo/repository-standards/actions/runs/47585555759/job/145879984814)
still failed before collection with estate_credential_unavailable on
`d78dbd7a8c7ed3f5f80541a629d2b4d4cb503e33`; publication skipped. This is the
current blocked checkpoint, not a new estate census.

## Implementation boundary

The proposed `estate_lifecycle_lineage.observe_lineage` accepts an explicit
single repository ID, owner, F01 v1 snapshot and independently sourced canonical
SHA-256 expectation. The caller must qualify the schema, provenance and
credential scope. Reuse the existing semantic validator and bounded API.get
transport. Reject partial/stale/ambiguous inventory before a read. Hold empty,
archived/disabled, unstable or invalid target/head. At most four logical GET
calls: metadata, ref, ref, metadata. Existing transport retries and request
budget remain in force. Compare exact name, ID, owner, branch, flags, visibility
and head against the supplied snapshot, and require both direct parent
observations and any reported network root to agree. The returned upstream_id
is the direct parent ID, never the network root. A current non-fork without a
parent or source observes no current parent; historical origin is unknown.
Internal visibility is held under the v1 private/public representation.
The interval is not atomic; ABA changes and provider misrepresentation are
outside this proof. Recheck snapshot digest and expiry after reads.

The private result may supply an observation record for the F02 preview.
It does not supply approved, origin, authenticated owner decision or a
structural audit ID/head binding. No automatic conversion into an approved
binding, persistence, publication or live workflow wiring. All authority and
snapshot verification flags remain false.

## Focused qualification

Test-first local Python 3.13.5: missing-module RED, then ten synthetic
provider-reply tests GREEN. Code and test Git blobs match the tested files.
The F01 validator/fixture support is reconstructed from the inspected functions
in a local harness, not a full native checkout. No real provider calls were
made by the helper. Require full hosted Python 3.15.2 tests, review and an
authorized, exact-scope native canary before operational use.

## Next acceptance

Obtain an actual authenticated private F01 snapshot and validate its receipt.
Qualify a single native read-only observation, then bind the existing
structural audit to exact independently observed IDs/heads, qualify
authenticated owner dispositions and private receipt integration. Retain
existing F02/F03 writer/approval/security gates. No actual repository
visibility changes, retirement or complete restore are implied.
