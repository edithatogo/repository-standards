# Digital Equity source-integrity finding review

## Exact scope and independent classification

The failed [consumer privacy run 50563566595](https://github.com/edithatogo/digitalequity/actions/runs/50563566595)
checked PR 52 at head `742bfb5381011ccde018887455d9490dfbdbe786` against
`f257b1e79e4634b9c8d93042a2c7187ef021fa46`. Its actual checkout was GitHub's
synthetic merge `cca7a89a6b825424eb5fb56ba4af246ec2a55936`. The unchanged
scanner reproduced four `generic-api-key` findings: two original occurrences
and two merge copies. Raw matches and the private scanner report are not
published.

| Original occurrence | Independently established role and limitation |
| --- | --- |
| [Receipt at 4eec48a, line 218](https://github.com/edithatogo/digitalequity/blob/4eec48abbad4abcacf22bcf9eb215a6283f9bfc9/conductor/verification/continuation-20261219/shared-runtime.json#L199-L220) | A value in `producer.runtime_logs_sha256`, keyed by `logs/secrets_-final.log`, among the typed test-log/artifact digest inventory. Independent source review established that this is artifact-integrity metadata with no authentication or executable-parameter role. The original 49-test log is unavailable. Its payload preimage was not reproduced, and this review does not renew the historical runtime result. |
| [Source record at a6bb432, line 965](https://github.com/edithatogo/digitalequity/blob/a6bb43266398a3108607a0dca94865fd1c44aae9/conductor/sources.md#L946-L967) | The documentary checksum of the public [MyHospitals OpenAPI schema](https://myhospitalsapi.aihw.gov.au/swagger/v1/swagger.json). Independent hashing of the retained 131,614-byte OpenAPI 3.0.4, info version 1.0 document reproduced the historical match. A fresh official response was byte-identical. It grants no analytical acquisition or source-use approval. |

The retained OpenAPI bytes came from
`digitalequity-track02-source-and-development-evidence.tar.gz`, member
`track02-sources/myhospitals/openapi.json`. The initial direct retrieval failed;
the later normal HTTPS request succeeded with the approved CA bundle and a
browser user-agent. Neither TLS verification nor source access controls were
disabled. Public visibility and hexadecimal shape alone were not the review
criteria for either finding.

The log disposition is deliberately narrower than an executed-payload proof.
Its evidence is the immutable typed artifact inventory and independently
reviewed noncredential role. No log contents were reconstructed, no fresh
49-test result was invented, and no unrelated output-hashing routine is claimed
as the historical receipt's writer. The original qualification limitations
remain intact.

## Merge copies without altering historical evidence

The original exact registry gains only the two observed introducing identities.
All 307 previous entries, including the concurrently received CTW review, remain
identical and ordered. The 309-entry file is 237,950 bytes. The 232 KiB bound
left only 1,117 bytes before these two additions, so it increases to 240 KiB.
The exact-limit and one-byte-over tests still enforce a hard bound.

The source anchor is the already published
[`742bfb5381011ccde018887455d9490dfbdbe786`](https://github.com/edithatogo/digitalequity/commit/742bfb5381011ccde018887455d9490dfbdbe786).
It is an ancestor of the hosted synthetic merge. The anchored receipt and
source document differ from their original introducing blobs, so their complete
bodies were separately bound; their two reviewed occurrences are unchanged.
The anchored source lines are 218 and 991 respectively.

| Anchored artifact | Complete Git blob |
| --- | --- |
| `conductor/verification/continuation-20261219/shared-runtime.json` | `4ab1b7dac1fc6c74ec80fed7cf87c5f3e0b8f027` |
| `conductor/sources.md` | `029898dac535e9860520cb37b8a92db4da017420` |

The additional [closed registry](reviewed-merge-copies.json) also pins each
complete body's SHA-256, original review and anchored line. The production
matcher verifies real Git ancestry, two-parent merge structure, regular-file
mode, unchanged complete blob, body checksum and the exact private match
preimage. It never fills in an unknown future commit by analogy. A later merge
can qualify only by satisfying the same independently bound artifact proof.
An altered file, copied value on a different lineage, nonmerge commit or staged
match remains blocking. The consumer preserves both anchored artifacts in full.

The new data file is part of the pinned producer's scanner closure. A consumer
that adopts this producer must record it alongside the original registry and
scanner source. Removing its exact bindings or reverting the producer pin
restores blocking behavior; no historical receipt is rewritten.

## Qualification and receiving boundary

The [behavioral tests](../tests/test_secrets_merge_copies.py) use invented
values and disposable Git histories. They cover the real Gitleaks result,
every match coordinate, source identity, actual preimage, complete-file
changes, unrelated lineage, file-mode changes, ordinary commits, staged input,
unreviewed neighbors, missing data and exact-size/one-byte-over registry limits.

The [source canary](../.github/workflows/digitalequity-privacy-qualification.yml)
fetches only the immutable consumer source with complete ancestry. It constructs
a two-parent merge against the pinned historical base in a fresh disposable
repository; it does not execute consumer code. An observer recognizes only the
four reviewed identity/blob combinations and delegates every admission to the
production scanner. Only complete identity and aggregate agreement may emit
the fixed public receipt. Unknown values and scanner-derived details are not
serialized. The canary is separate software qualification, not a receiving
run or a natural scheduler event.

Before the log disposition was admitted, the private exact-hosted-range replay
with only the independently reproduced OpenAPI review enabled returned four
detected, two reviewed and two blocking findings, exit 1. This retained partial
result is not a pass. The original four-blocking result also remains retained.
After the executor recovered, the complete focused mechanism and immutable-source
canary passed 18 tests with no skips on CPython 3.15.1 and checksum-verified
Gitleaks 8.30.1. The historical hosted range then replayed with four detected,
four reviewed and zero blocking findings, exit 0. This is a local replay of
that historical source, not a fresh consumer receiving run.

The broader secrets suite ran 90 tests: 87 passed and three explicitly skipped
unrequested Align, CTW and OSF source checkouts. Their synthetic native controls
ran; their separate exact-source canaries are not claimed from these skips.
The final registry serialization preserved every prior byte rather than
reformatting old records. The current test also permits unrelated later reviews
to be appended while requiring the exact prior prefix and both Digital Equity
original and copy bindings. Its five-case registry/source replay then passed
with no skips and four exact native findings reviewed. These overlapping test runs
are separate evidence, not an additive unique-test total. The
[qualification receipt](../conductor/tracks/privacy_secrets_rollout_20261110/evidence/digitalequity-source-review-20261220.json)
binds the exact software/data inputs and preserves the failed earlier scopes.

The broader 38-finding scan of a different retained receiving history remains
a separate review scope. This bounded increment does not claim that every
historical merge, ref or artifact is admitted or that a complete full audit
has passed. Central policy, shared-action canary, independent current-source
review, protected producer reception, explicit consumer pin adoption and a
fresh consumer receiving scan remain required. Natural schedule evidence,
controller activation and scientific acceptance are separate gates.

## Reconciliation with received routing review

The candidate now includes main `21c97b2d69c622dde35599423f75c673e9c6e96d`
through an ordinary merge. Its rare-venomics routing review, test and workflow
are preserved. All 308 registry entries from that main remain identical and
ordered; the two Digital Equity entries follow them. The combined registry
has 310 entries and 238796 bytes, within the unchanged 240 KiB bound.
The Digital Equity matcher and exact whole-file copy registry are unchanged.
The earlier local receipt belongs to its named pre-merge source; the combined
source requires fresh qualification and hosted receiving evidence.
