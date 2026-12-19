# Debian security upgrades and image triage — 2 December 2026

Status: **three vendor package updates implemented; signed input verification,
focused tests and initial source-bound native image qualification complete.**
The native result below applies to its exact source; later source revisions
require their own qualification before merge.
This record does not accept the remaining vulnerabilities or qualify a release,
registered runner, application adapter, model execution or consumer deployment.

Receiving base: `bbccb1be9b2347ca6791241730dfb099ce40cfa4`. The candidate extends
the current trixie package contract and preserves the Python 3.15.2 image,
Node donor, signed Git 2.56.1 build and #244 Gitleaks rebuild. The
[earlier Debian reconciliation](debian13-reconciliation-20261130.md) still
governs the historical compiler and OpenSSL experiments.

## Reviewed image and actual finding scope

The original artifact from [run 46825847604, attempt 1](https://github.com/edithatogo/repository-standards/actions/runs/46825847604)
was downloaded and verified before parsing: artifact `15578227743`,
`offline-image-evidence-46825847604-1`, 16,645,686 bytes, SHA-256
`9817b438d3b352fe521cf4cc947c4538290d75df74b9dbee55db418f371212d0`.
Its policy source is `282c013113c5f687139ba200fc78c3a5c9731b64`, image digest
`sha256:4740c163f322d6725fe29c835b02388184e73daa67753a992b5f608ef0ecd730`,
and configuration ID
`sha256:aaa8873d8ffca9f03834b71d65b7b3e2f412708cf49bde36c763dc09ddc0b800`.
The eight actual controls and their common image/source bindings were reviewed.
Those results apply to that source and image.

The retained all-layer Grype result has **239 matches across 99 primary advisory
IDs**, with 0 Critical, 86 High, 79 Medium, 15 Low, 56 Negligible and 3 Unknown;
there are no ignored matches. Of these, 231 describe Debian packages and eight
describe the Python binary. No npm matches remain in this artifact. Every
matched package name/version also occurs in the final squashed SPDX inventory;
all 231 Debian matches agree with the installed package receipt. None of these
239 matches can therefore be dismissed as a removed-layer-only record on this
evidence. Source-package matching alone does not prove that every advisory is
reachable through every installed binary.

| Source package | Matched binary packages | Matches | High |
| --- | ---: | ---: | ---: |
| util-linux | 9 | 54 | 36 |
| openssl | 3 | 42 | 27 |
| gcc-14 | 5 | 35 | 10 |
| glibc | 2 | 28 | 2 |
| sqlite3 | 1 | 14 | 3 |
| systemd | 2 | 12 | 0 |
| python | 1 | 8 | 0 |
| ncurses | 4 | 8 | 4 |
| pam | 4 | 8 | 0 |
| shadow | 2 | 6 | 0 |
| perl | 1 | 5 | 2 |
| tar | 1 | 4 | 0 |
| coreutils | 1 | 4 | 0 |
| acl | 1 | 2 | 2 |
| apt | 2 | 2 | 0 |
| dash | 1 | 2 | 0 |
| dpkg | 1 | 1 | 0 |
| libzstd | 1 | 1 | 0 |
| attr | 1 | 1 | 0 |
| bzip2 | 1 | 1 | 0 |
| diffutils | 1 | 1 | 0 |

The [Debian security tracker snapshot](https://security-tracker.debian.org/tracker/data/json)
retrieved on 2 December at 07:44 UTC has SHA-256
`c6412c1a9d630739a104048d7988ef8ac22da803eb2eb1a3dbd6fe873d9b463d`
and Last-Modified `2026-12-02T07:12:11Z`. It records 228 of the matched Debian
package/advisory pairs as open in trixie, and three as resolved in the versions
below. It supplies no current trixie fixed version for the 86 High matches.
The scanner database was built at `2026-12-01T06:28:10Z`; its severity labels
remain distinct from vendor severity and package applicability decisions.

## Three approved package replacements

| Package | Original version | Target version | Architecture | Bytes | Advisory addressed |
| --- | --- | --- | --- | ---: | --- |
| libzstd1 | `1.5.7+dfsg-1` | `1.5.7+dfsg-1+deb13u1` | amd64 | 304140 | [CVE-2026-124851 / DSA-6657-1](https://security-tracker.debian.org/tracker/DSA-6657-1), one Low match |
| login.defs | `1:4.17.4-2` | `1:4.17.4-2+deb13u1` | all | 186196 | [CVE-2026-135901 / DSA-6661-1](https://security-tracker.debian.org/tracker/DSA-6661-1), one Unknown match |
| passwd | `1:4.17.4-2` | `1:4.17.4-2+deb13u1` | amd64 | 1228272 | [CVE-2026-135901 / DSA-6661-1](https://security-tracker.debian.org/tracker/DSA-6661-1), one Unknown match |

The exact public archive URLs, lengths and hashes are committed in
[`os-packages.json`](../../../security/offline-ai/provision/os-packages.json):

| Archive | SHA-256 |
| --- | --- |
| `libzstd1_1.5.7+dfsg-1+deb13u1_amd64.deb` | `23a6f8a774d5dceda5f759b4ecdcdd652dfbefbf8271912e6a7ab0ee3250dc75` |
| `login.defs_4.17.4-2+deb13u1_all.deb` | `5573474d7bdfab60b27abdb6cbd5c5d4bf898e86d17fd8956eed6a4ebf1a4246` |
| `passwd_4.17.4-2+deb13u1_amd64.deb` | `e7f364ab275542ba9cfdf0c6bec9276fbac3ef6fe27d3a65674bd29ba3d32096` |

Both reviewers verified the actual downloaded archives against the signed index,
including native `dpkg-deb` package, version and architecture fields. Their
source fields are `libzstd` and `shadow`. Read-only native Debian comparisons
confirmed that all three versions are strictly newer and that every declared
dependency is already present at a sufficient version in the original base.
No archive was installed during input verification.

### Signed index chain

The [trixie-security InRelease](https://deb.debian.org/debian-security/dists/trixie-security/InRelease)
is 43,409 bytes with SHA-256
`e678ffeaf57ed012f96c44b226d11dbe4c10f94a3b72a3a0604e8e1d9fa3d76e`.
Its date is `2026-12-01T19:40:01Z` and its validity ends at
`2026-12-08T19:40:01Z`, after the verification time. Verification used the
installed public Debian archive keyring, SHA-256
`506b815cbb32d9b6066b4a2aa524071e071761e7e7f68c3ac74f3061ba852017`,
with automatic key retrieval disabled. Both signatures were valid:

| Archive key | Primary fingerprint | Signing subkey fingerprint |
| --- | --- | --- |
| Debian 13 / trixie security | `5E04A1E3223A19A20706E20F9904613D4CCE68C6` | `89C87ACEA5DD6B8E6A7068808E9F831205B4BA95` |
| Debian 12 / bookworm security | `05AB90340C0C5E797F44A8C8254CF3B5AEC0A8F0` | `B0CAB9266E8C3929798B3EEEBDE6D2B9216EC7A8` |

That signed file authenticates the
[amd64 Packages.xz](https://deb.debian.org/debian-security/dists/trixie-security/main/binary-amd64/Packages.xz),
312,776 bytes, SHA-256
`ede80d5286ef01a575b127ec0b5d3f7f4a081a8a14cee65479ebfe60b4c7e736`.
The selected package records authenticate each archive's filename, identity,
length and digest. This is a recorded acquisition-time chain; the offline
installer consumes the reviewed immutable archive pins and does not fetch or
re-interpret a live index. Main trixie runtime-library pins are unchanged.

## Installation contract and validation

Schema 4 introduces `base_upgrades`, mapping each replacement package to its
exact original version. Its keys must equal the supplied/archive overlap with
`required_base`, and every original version must match that immutable baseline.
The base count must be an integer equal to the baseline size. Schema, size,
version and map type errors fail closed; schemas 1–3 retain the disjoint-package
contract. The original 88-package map and dpkg-status hash remain unchanged.

Preparation and installation both run `dpkg --compare-versions TARGET gt OLD`
with the existing fixed command environment. Installation verifies the original
dpkg-status digest and architecture, then queries the complete package database
and requires the exact original inventory, configured states and empty
`dpkg --audit`. After installing only the five pinned archives offline, it
requires the exact 90-package final inventory, configured states and audit.
Extra packages and unapproved overlaps cannot pass. The hosted qualification
compares the preparation and installation receipts' upgrade maps along with
their existing source/catalog identities.

The focused test run used Python 3.15.2. New controls first produced 15 failing
assertions against the unchanged implementation, then all **26 focused methods
passed in 0.217 seconds**. They cover valid upgrades, missing/extra/wrong upgrade
markers, malformed types, legacy compatibility, equal versions, epoch and
pre-release downgrades using native Debian ordering, extra/missing/changed
original packages, extra final packages, unconfigured states, audit failures,
private fixed diagnostics and the executed hosted receipt comparison. These
tests use synthetic package fixtures and do not qualify a Docker image.

Local review receipts are retained under `/tmp/offline-image-triage-20261202`:

| Receipt | SHA-256 |
| --- | --- |
| `schema4-red.log` | `e2402b6431ec410fbe94c32b2ee602c8daac882a60bb61415e3d4a1b1e50b004` |
| `schema4-green.log` | `eda8bdebc9be0df7912e316ab2941cda7180e8930bfddb233d518820fa4298a6` |
| `debian-signature-verification.json` | `d909f9a222292595bb8380764e9624fb00d10854a89108907469119e9e30c00b` |
| `debian-native-metadata.json` | `a982ad012ec5edc0cac7a3ec252e02f93be6946e9565eba7d839bca281020ef4` |
| `debian-native-dependency-checks.json` | `498db8bf5365deabb49c8d76e68b52d19d76c9d936bae9e922236dfff1253aad` |
| `match-classification.json` | `96b7f5948c52540e2185d914c28ed450c1ee1c1873cd6dd7c23d3dd767cda3b7` |

The independent signed-input review is
`/tmp/offline-os-root-review-20261202/input-verification.json`, SHA-256
`9ff162df53bffe79319f8a823f83bb892d6a5d7439c960ecc1409c18d5467775`.
The canonical suite and evidence-schema acceptance must run on the integrated
final source, followed by actual image controls and new SPDX/Grype evidence.

## Initial native image result

[Run 46840063448, attempt 1](https://github.com/edithatogo/repository-standards/actions/runs/46840063448)
completed successfully for policy source
`3ca48b12ba935a0ed1990fb26f2382c6de4c7cb2` and pin-only head
`bd7d9b605886ba76323fbe956f3584f404b4386b`. Its original artifact
`15584918947`, `offline-image-evidence-46840063448-1`, is 16,651,670 bytes with
SHA-256 `42eb5e21b69ae4ac9a7852880452bc581ecf7799aff93e836e3bcd60df390d76`.
Both reviewers checked the provider metadata, original ZIP and bounded member
inventory before interpreting its receipts. The image is
`localhost/offline-ai-security@sha256:126b9cf8031e9230501b2b8f32175767a246aa1d529a05c8ae2ff1233b01a332`,
with configuration ID
`sha256:bb07ed81081f6de455d2950a690a9bf02292ce7820a5b696a3dcd50bdebdc56e`.

All eight native controls passed. The 15 policy-input hashes, asset manifest,
package catalog/preparer, local Git identity, complete 90-package installed map
and raw SBOM/scan receipt hashes agree with that source and image. Only the
three reviewed base package versions changed. Syft recorded 921 packages.
The dedicated Git scan still has zero matches, and its OSV comparison retains
the two previously confirmed fixes. This evidence is not a signed provenance
attestation or authority for a different checkout.

The receipt records a Grype database built at `2026-12-02T06:27:14Z`, with SHA-256
`269359ef718c44aea7988720fb0b443dc68f30fe3f84e36e7b3377fac7bb2254`.
The database bytes are not included in the archive. Its recorded identity
differs from the baseline database. The updated result has **239 matches
across 98 primary advisory IDs**: 0 Critical, 86 High, 79 Medium, 14 Low,
56 Negligible and 4 Unknown, with zero ignored matches. All 239 matched
name/version pairs remain present in the final squashed SPDX inventory, and
all 231 Debian matches agree with the installed versions. None can be
dismissed as a removed-layer-only record.

Comparing advisory/package identities separately from version changes shows
that the targeted `libzstd1` match for `CVE-2026-124851` and the two shadow
matches for `CVE-2026-135901` disappeared. The scan using the newer database
reports three additional records for
`CVE-2026-120666` for `libssl3t64`, `openssl` and `openssl-provider-legacy`,
all at `3.5.9-1~deb13u1`, labelled Unknown and not fixed in that scanner result.
Those three new records offset the three removed records. The unchanged total
does not mean the package updates failed, and it does not establish a clean
image. The new advisory's applicability and remediation remain part of the
separate vulnerability review.

The independent review receipt has SHA-256
`ae0eb067b8545b1c562b38af451f2272a996097f2991a7c0c21491629c9030d8`;
its decoded job log has SHA-256
`f696d7fcc7e973093ec9a681931ad2b25f43ca688325c5f0c18f924fb44c744f`.
The second review's original-archive and package/finding comparison has SHA-256
`fba8ed259a3c0745688f50580be80ec325888ccc1340af9ecb9be6d1b7189a79`.
The later CI runtime correction requires a new source/pin pair and fresh native
qualification; its observed run and original-artifact identities belong in
[PR #269](https://github.com/edithatogo/repository-standards/pull/269).

## Remaining vendor paths and gates

These three updates address the one Low and two Unknown matches identified
above. They do not address the High findings. Every future all-layer result
must still be checked against its own installed receipt and final squashed
inventory; no removed-layer-only exemption or reduced total is claimed here.

The smallest researched same-series upstream candidate for the OpenSSL High
findings is [OpenSSL 3.5.10](https://www.openssl-library.org/news/openssl-3.5-notes/),
released on 1 December. Its release fixes cover nine advisories labelled High
by Grype across three packages, plus three Medium advisories: 36 current
matches in total. OpenSSL labels the release's most severe security fix Low;
that vendor/scanner distinction does not authorize a downgrade or ignore.
[CVE-2026-121481](https://security-tracker.debian.org/tracker/CVE-2026-121481)
and [CVE-2026-95690](https://security-tracker.debian.org/tracker/CVE-2026-95690)
remain outside that fixed set. The release metadata identifies
`openssl-3.5.10.tar.gz`, 53,337,293 bytes, SHA-256
`809c73022dfbda5dc7c6c6908cb838d59cbbace61c02f4e6b5cbf0b3c456ca03`,
and upstream commit `938b2b47eb2a7c2d12fd0f23aa14b560249883ca`.
The source archive and its signature have not been downloaded and qualified in
this increment. A separate verified build/package path must establish which
libraries Python, Node and the scanner actually load, preserve package and
notice provenance, and pass the native image controls. No OpenSSL overlay or
historical #159 patch is activated here.

The [trixie util-linux record](https://security-tracker.debian.org/tracker/source-package/util-linux)
still has no stable fixed package for its High findings; newer upstream or
testing-distribution code requires a separately reviewed package/build path.
Python remains at the qualified 3.15.2. The
[Python release schedule](https://peps.python.org/pep-0790/) lists 3.15.3 for
8 December, and scanner references to 3.16.0 prereleases do not justify changing
the repository-wide interpreter pin.

Residual vulnerability review, binary redistribution/notice completeness,
isolated-runner registration, application interception acceptance and consumer
release pins remain their own gates. This package maintenance does not provide
those approvals or enable model execution.
