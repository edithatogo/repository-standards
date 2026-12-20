# Align exact source-digest finding review

The two exact historical reviews and their producer and consumer privacy
reception are verified. The [receiving evidence](#receiving-evidence--20-december-2026)
below closes only that bounded scope. Full Align A16 and estate-wide rollout
remain open; earlier failed and skipped attempts remain part of the record.

## Source and scope

The [failed Align privacy job](https://github.com/edithatogo/align/actions/runs/50559837391/job/156007635296)
reported four `generic-api-key` findings while scanning the PR commit range.
Two source locations contain the same canonical source-file checksum:

| Immutable occurrence | Established role |
| --- | --- |
| [Producer lock, line 30](https://github.com/edithatogo/align/blob/dc04b89d04131cb5461fa61f07f8e0717e49b262/conductor/standards-lock.json#L30) | Pinned producer source integrity |
| [Runtime check, line 37](https://github.com/edithatogo/align/blob/dc04b89d04131cb5461fa61f07f8e0717e49b262/scripts/verify.py#L37) | Verify the canonical scanner source before execution |

Independent recomputation from the immutable
[canonical source](https://github.com/edithatogo/repository-standards/blob/1fea75cea56f0a71a789c62422e32418aff5bcdb/scripts/secrets_scan.py)
and its [Git blob](https://api.github.com/repos/edithatogo/repository-standards/git/blobs/a313cc454b302b9f0852711c2860cc34505b890e)
reproduced both checksum values. The source has 18,982 bytes. The fields verify
public source integrity; they are not authentication material. Public visibility
alone is not the basis for the review.

The initial safe log does not expose scanner commits or captured-value digests.
At initial review the two original-commit identities were **candidates pending
the real native canary**, not an assertion that all four reported occurrences
were admitted. The [source canary](../.github/workflows/align-privacy-qualification.yml)
was required to establish those exact identities before protected producer
acceptance; its later execution is recorded below.

## Exact observation and unchanged admission

The canary fetches only the immutable Align commit and its complete ancestry
into a new detached repository with no other refs. A separate immutable producer
source fetch supplies the independent source digest proof; none of that fetched
source is executed. Checksum-verified Gitleaks 8.30.1 runs through the unchanged
production private-report wrapper.

An observer recognizes only the independently reviewed value digest at the two
exact paths, rules and starting lines. It binds the actual scanner commits and
source Git blobs, then delegates to the original matcher. The observer grants
no admission. Complete identity equality and exactly two detected, two reviewed
and zero blocking findings must hold before a fixed aggregate is printed.
Disagreements emit fixed diagnostics without raw matches or observed identities.

Review and reception cover only the two original historical occurrences. Staged inputs, changed
values, changed coordinates, other commits and temporary merge occurrences still
block. No scanner rule, ignore file, inline allow or generic hash exemption is
introduced. All 304 earlier entries remain semantically identical and ordered;
the existing 232 KiB registry limit remains unchanged.

## Cleartext checksum manifest and historical preservation

The received consumer uses an ordinary `sha256sum` manifest for new source-pin
serialization: the same complete visible checksum, two spaces, and the exact
relative source path. This represents source integrity in its standard format;
there is no encoding, splitting, encryption or omitted value. The consumer must
retain strict parsing, a complete required inventory, path containment and
exact-byte verification. An ordinary `sha256sum --check` reproduces the checksum.

The original commits remain in history and remain detectable. Their exact
admissions are still required. This serialization change does not grant an
exception to another credential-shaped assignment or a temporary merge.
The native synthetic control checks manifest integrity, detects changed source,
retains historical detection, and requires a neighboring unreviewed assignment
to block. These invented fixture values contain no production matched value.

## Acceptance gates

Before producer acceptance, require the current complete policy suite, real
scanner positive and negative controls, the exact-source canary, shared privacy
qualification, independent review and ordinary protected checks. Initial local
structural tests and any capability skips are not native execution evidence.
The producer and consumer receiving boundaries remain separate.

### Pre-reception attempts

The following attempt records preserve the state before reception. Their local
failures and skips are unchanged by the later hosted executions.

The initial local module run used Python 3.12.16: five structural/output tests
passed and two native/source canaries were skipped because their isolated
tooling and source checkouts were unavailable. No native pass is claimed from
that run. The dedicated hosted workflow supplies all three required inputs and
checks that its Gitleaks binary is executable before invoking the same module.

A subsequent local run installed Gitleaks 8.30.1 through the unchanged canonical
installer with its release checksum verified. The focused Align, scanner, OSF
and catalogue test modules then completed 66 tests in 159.138 seconds on Python
3.12.16: 64 passed and two source-checkout canaries were explicitly skipped.
The Align native synthetic controls passed for every identity field mismatch,
staged input, a separate merge, changed source integrity and an unreviewed
neighbor. The immutable producer source proof also passed locally against the
18,982 original bytes and their Git blob. Ordinary HTTPS Git acquisition of the
Align source failed certificate verification; no TLS override was used. The
dedicated hosted exact-source canary and complete producer policy suite remain
required. The initial skipped attempt is retained rather than reclassified.
The final Align module was also rerun separately against the candidate code:
eight tests in 14.989 seconds, seven passed and only its exact-source canary
skipped. This includes the native Git blob header regression and synthetic
scanner controls.

After protected producer integration, Align requires an explicit immutable
producer pin update, compatible isolated privacy tooling, its full required
checks and an observed receiving privacy scan. The old privacy wrapper's 224 KiB
limit cannot consume the current registry, so changing only its data file is
insufficient. Align's product Python runtime and existing analysis are unchanged.
Preserve the initial failed run and record final source/run identities. No A16,
scientific, release or estate-wide acceptance follows from these two reviews.

## Receiving evidence — 20 December 2026

[Producer PR #614](https://github.com/edithatogo/repository-standards/pull/614)
was received at
[`d88303bf133e887c68a05602c462b5f8fd3f894e`](https://github.com/edithatogo/repository-standards/commit/d88303bf133e887c68a05602c462b5f8fd3f894e),
preserving reviewed tree `9e62431c09b4b17ebe6b1c76b2713671768b6d3a`
from candidate `92d2db5c35b99796f0d32629857df49fb14408c7`. Independent
review confirmed the six-file scope, unchanged scanner/matcher/configuration
and size bound, and semantic and ordering equality for all 304 earlier entries.

The receiving
[immutable-source canary](https://github.com/edithatogo/repository-standards/actions/runs/50562654673/job/156016494215)
ran eight tests in 4.553 seconds with no skips. Checksum-verified Gitleaks
8.30.1 observed the complete ancestry of original Align commit
`dc04b89d04131cb5461fa61f07f8e0717e49b262`, independently recomputed the
source digest, and reported exactly two detected, two reviewed and zero
blocking findings. This qualifies only those original identities. The initial
four-finding failure and temporary-merge rejection remain unchanged.

Producer receiving checks passed, including the
[complete policy gate](https://github.com/edithatogo/repository-standards/actions/runs/50562654694),
[privacy and secrets](https://github.com/edithatogo/repository-standards/actions/runs/50562654606)
and [privacy guard tests](https://github.com/edithatogo/repository-standards/actions/runs/50562654707).
The reviewed candidate's
[offline image qualification](https://github.com/edithatogo/repository-standards/actions/runs/50561566255)
also passed. This records qualification without granting new image publication
or broader operational acceptance.

[Align PR #5](https://github.com/edithatogo/align/pull/5) was received at
[`7c3cb90bec9845a913174ec3faac32f79c604d0b`](https://github.com/edithatogo/align/commit/7c3cb90bec9845a913174ec3faac32f79c604d0b),
preserving candidate tree `f3b989006343a4496c7c3dd0086f9bd5a615f65f`.
Its [received lock](https://github.com/edithatogo/align/blob/7c3cb90bec9845a913174ec3faac32f79c604d0b/conductor/standards-lock.json)
pins producer `d88303bf133e887c68a05602c462b5f8fd3f894e`. Assurance
Python remains 3.15.3; canonical and isolated privacy Python are 3.15.1.
The complete 23-file source manifest and required inventory are checked
before provisioning, including the current privacy wheel builder.

The receiving
[deep assurance job](https://github.com/edithatogo/align/actions/runs/50564141513/job/156021180601)
passed all 18 implemented-scope checks and the 101-test inventory, with actual
additional-seed runs for 20261221 and 20261222. Receiving
[privacy](https://github.com/edithatogo/align/actions/runs/50564141547) and
[plan validation](https://github.com/edithatogo/align/actions/runs/50564141576)
also passed. These executions receive the bounded producer adoption and
consumer privacy check. Bootstrap Rust execution does not qualify mapping
behavior or native coverage.

The separate receiving
[coverage submission job](https://github.com/edithatogo/align/actions/runs/50564141513/job/156022174959)
completed successfully. External Codecov processing is not verified by this
record. Full A16 prerequisite/domain/native acceptance, estate-wide rollout,
scientific validation, release and publication retain their own evidence
requirements. The work did not run or requalify RACMA analyses.
