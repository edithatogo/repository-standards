# Align exact source-digest finding review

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
The two original-commit identities are therefore **candidates pending the real
native canary**, not an assertion that all four reported occurrences are admitted.
The [source canary](../.github/workflows/align-privacy-qualification.yml) must
establish those exact identities before protected producer acceptance.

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

Only the original historical occurrences are proposed. Staged inputs, changed
values, changed coordinates, other commits and temporary merge occurrences still
block. No scanner rule, ignore file, inline allow or generic hash exemption is
introduced. All 304 earlier entries remain semantically identical and ordered;
the existing 232 KiB registry limit remains unchanged.

## Cleartext checksum manifest and historical preservation

The consumer will use an ordinary `sha256sum` manifest for new source-pin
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
