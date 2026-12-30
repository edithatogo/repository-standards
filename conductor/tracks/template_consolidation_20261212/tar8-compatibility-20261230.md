# Maintained tar major-version compatibility — 30 December 2026

## Decision and ownership

**Do not replace the locked npm distribution's tar dependency with tar 8.2.3.**
The official package fails both existing ordinary stream-contract entry points
and a benign local npm packaging operation on the required runtime. No package,
lock, archive, monitor, advisory admission or test has been changed to accept it.

This assessment belongs to the existing `template_consolidation_20261212`
distribution owner. The root integration owner assigned one contributor to
isolated local branch `fix/starter-tar8-maintenance-20261230`, based on received
`a4e9b02632aab16a77fdea5474c763414588099a`. Fresh main, open-PR, branch and
dashboard inspection found only unrelated open PR #794; its thirteen owned
privacy paths are excluded. Retained historical npm branches were not modified
or treated as new active implementations. The original 48-file ownership and
receiving-failure packet was independently hash-checked before this work.

## Original receiving failure remains unresolved

The Node and docs jobs in receiving
[run 52615738107](https://github.com/edithatogo/repository-standards/actions/runs/52615738107)
reported zero vulnerabilities in the ordinary npm audit, then failed the separate
original-tar-identity monitor. Its response contains 24 records versus the prior
22 reviewed records. The newly observed records are
[GHSA-9pfw-68pj-348w](https://github.com/advisories/GHSA-9pfw-68pj-348w) and
[GHSA-hjrx-998g-jwmr](https://github.com/advisories/GHSA-hjrx-998g-jwmr).
Both original job receipts and response archives remain evidence of that failed
closed gate. Successful ordinary functionality below does not adjudicate those
records or establish that the current private backport contains their fixes.

## Verified candidate and execution identity

The candidate is official `tar@8.2.3`, source commit
[`25e6983ca08a87a91b7500945848e73a97128073`](https://github.com/isaacs/node-tar/tree/25e6983ca08a87a91b7500945848e73a97128073),
with declared BlueOak-1.0.0 licensing and Node `>=22`. The downloaded registry
archive matches its published SHA-512 integrity and has SHA-256
`sha256:6daf1985a393659648aa9a3a7d845fb5157f88cb511437a943008ccecae65ea8`.
All 382 regular archive files were inventoried. All 44 packaged source,
package-metadata, README and licence files checked against the immutable Git
source are byte-identical. An independent rebuild of the compiled tar8 package
was not attempted after the compatibility gate failed.

Actual execution used **Node 26.15.0 on Linux x86_64**, restored from the official
archive and verified against its official SHA-256 list. The existing frozen npm
graph installed 144 packages with lifecycle scripts disabled. The committed
lock remained unchanged, and all 416 upstream npm source-file digests in the
existing reconstruction provenance matched installed npm 12.2.3.

For the exploratory comparison, a separate copy of that installed graph had
only its installed tar directory replaced with the verified official package.
This is an isolated compatibility probe, not a regenerated lock, supported
distribution, release candidate or new repository dependency configuration.
npm 12.2.3's original declared tar range remains `^7.5.22`.

The first exploratory copy dereferenced existing dependency symlinks; its
subsequent exact non-tar identity assertion failed. Those original executions
are retained. The corrected copy preserves symlinks and verifies all 2,727
non-tar file, mode and link identities plus all 382 official tar file identities.
The three affected candidate CLI operations were repeated after correction;
the ordinary packaging failure below remained unchanged.

## Observed ordinary results

| Check | Received distribution | Isolated official tar8 substitution |
| --- | --- | --- |
| Existing CommonJS ordinary stream matrix | All 18 cases pass | Fails before codec cases: immediate read of the requested synchronous archive returns `ENOENT` |
| Existing ESM ordinary stream matrix | All 18 cases pass | Same failure before codec cases |
| npm version | 12.2.3 | 12.2.3 |
| Existing no-init boundary | Expected exit 1, `EINITDISABLED`, no project files written | Same expected rejection; restriction remains intact |
| Offline `npm pack` of one ordinary local package, lifecycle scripts disabled | Pass; archive produced | Exit 1: `source.once is not a function` |

The unchanged stream matrix uses a normal 256 KiB incompressible local file.
The packaging fixture contains one ordinary JavaScript file and a small
manifest. No vulnerability reproductions or upstream security-target fixtures
were run. Generated Node/docs Starter execution with tar8 was not attempted
after these dependency-level failures; it is neither passed nor skipped by
a test runner.

The pinned official API explains the mismatch: synchronous creation uses
`createSync`; ordinary archive production uses web-stream interfaces; the
parser is pull-based. The current pacote integration expects Node stream
methods on `tar.c()` output. Its actual `npm pack` failure confirms a practical
integration mismatch. Because npm declares tar7, this failed major override is
not a defect claim against tar8 and does not justify an upstream bug report.

## Precise remaining prerequisite

The maintenance owner needs either a maintained npm/pacote graph explicitly
compatible with tar8, or a separately reviewed implementation that meets the
existing CLI, stream and Starter acceptance criteria. A version-only override
or weakening those contracts is insufficient. The alternative is a separately
scoped assessment of verified maintained-source corrections through the
existing tar7 reconstruction process, preserving exact patch/source identities,
licences, advisory coverage and actual qualification requirements.

The two new original-identity records remain unadmitted. A real correction still
requires source reconstruction, a frozen complete dependency graph, relevant
ordinary regressions, intact audit and monitor gates, independent review, exact
hosted qualification and ordinary protected receiving. The no-init restriction
also remains until its separate upstream graph and contract are qualified.

The [structured assessment](tar8-compatibility-20261230.json) binds actual logs,
hash inventories, runtime, failures and nonexecuted gates. Full local evidence
is retained under `evidence/rs-starter-tar8-qualification-20261230`. No remote
candidate, package publication or protected receiving occurred in this assessment.
