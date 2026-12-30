# GL-KVM public source identities — 29 December 2026

## Scope and source proof

This bounded increment belongs to
[the existing privacy rollout](../conductor/tracks/privacy_secrets_rollout_20261110/plan.md).
Its initial producer base is `53edc302560029ea40f9f39bf535f52abd7660fb`. The contemporaneous
open producer PR #793 changes conflict-evaluation paths, with no overlap in
the findings registry, this review, its test or the privacy track.

Consumer [PR #79](https://github.com/edithatogo/glkvm-8021x/pull/79) introduced
two source-integrity fields at
[`3dd13872e0723b1464d26e496e47b661ee22cca2`](https://github.com/edithatogo/glkvm-8021x/commit/3dd13872e0723b1464d26e496e47b661ee22cca2):
`credential_blob` and `credential_sha256` in
[`conductor/readiness.json`](https://github.com/edithatogo/glkvm-8021x/blob/3dd13872e0723b1464d26e496e47b661ee22cca2/conductor/readiness.json),
lines 903 and 904. Recomputing the Git blob identity and SHA-256 from the exact
6,311 public bytes of
[`ipkvm/src/creds.rs`](https://github.com/edithatogo/glkvm-8021x/blob/3dd13872e0723b1464d26e496e47b661ee22cca2/ipkvm/src/creds.rs)
reproduces those fields. They identify reviewed source bytes and have no
authentication role. Public visibility alone is not the reason for admission.

The complete readiness blob is `66c03b292d154a30a8d678ad2cd566030b38ff10`, with
SHA-256 `406fb435f9ce7882798668f4342e2e98a1697e72a364d46f801ae0e72b18e34c`.
The original candidate and actual temporary merge
`f48ce1becb80b4295230c92490e382fcf5222fc8` contain that same blob. The merge's
parents are received main `e51b1cbc32897c55e0cef298d4f29d6c1a28c152` and the
candidate above. Independent source adjudication and a fresh native scan
agree with the original failed hosted log, whose SHA-256 is
`ee43bdb8e275775e1e75f154f9c0675d390f0f137ba485370735972398c06185`.

Only these original exact identities are appended:

| Commit | Path | Rule | Line | Matched-value SHA-256 |
| --- | --- | --- | ---: | --- |
| `3dd13872e0723b1464d26e496e47b661ee22cca2` | `conductor/readiness.json` | `generic-api-key` | 903 | `16cde04ae7487c03df5859156a2bbd7b9c22fcd5d3ff62a0b2a2f5faa723d438` |
| `3dd13872e0723b1464d26e496e47b661ee22cca2` | `conductor/readiness.json` | `generic-api-key` | 904 | `e84d189e4dffb29a4449066330dcb88ac882daf19f32896a7f644eaa87a501d9` |

Raw matched values and scanner reports are not copied into this review or
its fixtures. The unchanged trusted scanner keeps its temporary report
private and deletes it on exit. The observer records identities only after
the private value agrees with the independently recomputed public source.

## Actual native observations

The current checksum-verifying installer supplied Gitleaks 8.30.1. Its Linux
x64 archive digest remains
`551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb`;
the installed executable is 21,958,840 bytes with SHA-256
`88f91962aa2f93ac6ab281d553b9e125f5197bbbce38f9f2437f7299c32e5509`.
The Python test runtime was 3.14.11. These are local native scanner results,
not hosted qualification or consumer receiving evidence.

| Scope | Registry | Detected | Reviewed | Blocking | Exit |
| --- | --- | ---: | ---: | ---: | ---: |
| Complete locally reachable original-candidate history | Received producer | 3 | 1 | 2 | 1 |
| Complete locally reachable actual test-merge history | Received producer | 5 | 1 | 4 | 1 |
| Complete locally reachable original-candidate history | Candidate with the two new reviews withheld | 3 | 1 | 2 | 1 |
| Complete locally reachable original-candidate history | Candidate | 3 | 3 | 0 | 0 |
| Received consumer main through actual temporary merge | Candidate | 4 | 2 | 2 | 1 |

The temporary merge remains unreviewed. A current consumer representation
using explicit `git-blob:` and `sha256:` content identifiers can preserve the
decoded identities without generating further ambiguous bare assignments.
The native synthetic test verifies that representation while still detecting
the original history. An explicit consumer change and fresh actual scan are
required; this producer does not edit consumer evidence or erase a failure.

## Registry preservation and capacity

Received main has 448 entries and 311,175 bytes, leaving only 121 bytes under
the existing 311,296-byte (304 KiB) cap. The two compact new entries require
984 additional bytes including their separators. Removing only inter-entry
whitespace would leave 311,697 bytes. Additional whitespace-only compaction
inside entries 1–23 produces **450 entries and 311,283 bytes**, leaving 13
bytes within the unchanged cap.

All 448 earlier parsed objects and their order remain exact. The raw object
text of entries 24–448 is also unchanged. A character-level check confirms
that compaction removes whitespace only outside JSON strings. The unchanged
448-entry canonical prefix is computed with
`json.dumps(entries[:448], sort_keys=True, separators=(',', ':'), ensure_ascii=True)`
and has SHA-256
`b89bb2b9b972c7d305915a141daf68b5a3f74dfeabd4f2f1f73dcafa47a8642b`.
The complete registry changes from
`efdd8da073652ff5ed02889d38f81e3b58644d1353e77c9a8a0c322a0c4543ae`
to `0e387f0840def992e9340fe92e5529352288d9580ad831ff839bcf409ba447dc`.
No scanner source, detector configuration, installer, admission comparison,
merge-copy registry or bound changes in this increment.

## Tests and original failures

[The focused test module](../tests/test_secrets_glkvm_source_review.py) binds
the two original identities, unchanged ordered prefix and unchanged cap.
An actual Gitleaks fixture uses invented source bytes and temporary Git
commits. It checks no review, one review, both reviews, each mismatched
identity coordinate, staged rejection, separate-merge rejection, explicit
current content identifiers, and an additional unreviewed credential pattern.
The optional pinned-source canary reads the original Git objects and checks
the native original-history and actual-merge boundaries above.

The first test invocation failed with one expected registry failure and one
test-harness error: it called a nonexistent `git_command` helper. Reusing the
existing `git_bytes` function corrected only the harness. Before changing
the registry, the corrected harness had two expected failures and two passes
(5.945 seconds). The original logs are retained; that error is not reported
as a scanner failure or a passing qualification.

After the exact registry update, all four focused tests passed in 6.735
seconds without skips. A subsequent run of `test_secrets_scan`, the new
module, and `test_privacy_line_exact` passed **52 tests** in 29.578 seconds
with zero failures and skips. This includes retained controls for mismatched
coordinates, staged input, unreviewed neighbors, complete commit coverage,
consumer override resistance, private-report cleanup and oversized registries.
The [sanitized record](glkvm-source-identity-review-20261229.json) binds these
actual logs. Full producer policy and exact hosted checks remain required.

The first documented changed-path preflight failed because the new worktree
had not initialized its locked Conductor submodule. After fetching the official
submodule at `7a5c560a4fdf5297be58594cc37527eb12790272`, the same preflight
passed all applicable checks in 2.8374 seconds. The initial failure remains
retained. Its isolated test phase does not inherit the optional native-source
fixture variables; the separate 52-test run above supplies that evidence.

A read-only smoke scan of the consumer's subsequent current readiness file
copied its 86,120 bytes into a temporary repository and observed zero detected,
reviewed or blocking findings. The source SHA-256 was
`fbcad33090331b16274b9f0a7723d0e7e53f9b44aa915b41090f91a423be7f7a`, and the
original file was unchanged during the scan. This qualifies only that byte
copy. A fresh scan of the final consumer commit and its actual history remains
required before receiving.

For the focused source canary, provide the verified `GITLEAKS_BINARY` and
`GLKVM_SOURCE_REVIEW_ROOT`: a complete isolated checkout, detached at the
original candidate, with no branch refs and the actual temporary merge object
available. Then run the existing test runner with `PYTHONPATH=scripts:tests`:

```sh
python -m unittest test_secrets_glkvm_source_review -v
```

Without that explicit source checkout, the canary reports a capability skip.
The actual local qualification above supplied it and had no skips.

## Consumer adoption from the current pin

The consumer currently pins
`17dd98be1b5e9851b19c79e0b6d622bd420e1992`. Compared with that pin, the received
producer base already contains these relevant changes:

- The composite action, its setup-action pins, scanner installer, trusted
  Gitleaks configuration, guard orchestration and runtime helper are identical.
- The Gitleaks wrapper's sole source difference is its previously received
  registry bound, 256 KiB to 304 KiB. That bound is unchanged here. Received
  exact entries increase from 368 to 448; the separate explicit merge-copy
  registry increases from two to 15 entries. This candidate adds only the two
  original consumer identities above and no merge-copy records.
- `privacy/install.sh` sets `UV_NO_CONFIG=1` so the isolated guard uses its
  own locks rather than a consumer's uv project configuration.
- The received Presidio wrapper accepts an optional exact-line hash on a
  trusted review. Such a review still binds path, entity, line, absolute span,
  matched-value digest and the `repository` profile. It hashes the complete
  line, excluding a terminal carriage return, rather than requiring the old
  complete-file blob identity. It does not allow arbitrary value or path
  matches, and it does not match the `sensitive` profile. The wrapper's file
  mode changed from executable to regular; the action invokes it through
  Python. Its registry increases from 273 to 279 entries. This candidate
  changes neither that behavior nor those records.

Adoption is therefore an explicit update to the protected producer revision,
not an assertion that all producer files are byte-identical to the old pin.
The consumer's separate Presidio observation remains incomplete: 18 advisory
findings, zero blocking findings, and one unscanned submodule. This exact
Gitleaks review does not resolve that coverage limitation.

Independent review of this actual candidate, producer hosted qualification
and protected receiving, an explicit consumer pin/representation update,
fresh consumer qualification and verification of the received commit remain
open gates. No scientific, hardware, release or production acceptance follows
from this source-metadata adjudication.

## Current-base integration before publication

The final publication check observed concurrent PR #793 received at
`9668b9383fb2b6af8d76bbddc5c285ff2e686305`. Its 16 paths are disjoint from
this package. The integrator carried all five reviewed files forward byte for
byte, then added this dated base reconciliation to the review and Conductor
record. The scanner, registry and test bytes are unchanged from reviewed
object `0bff77d5b83b3dc013860f26062d83222ed7922b`. Hosted qualification must
use the new integration base; historical local observations retain their
original source identities. No open producer PR remained at that check.

## PR #794 initial hosted failures and bounded correction

The first published candidate was
`cca3690b1301ed76f9af21768a6bb32a7779d4ba`, based on the received PR #793
above. Its actual temporary merge was
`019e8670138cefc9caa391fbc958d9712a452a11`. Both the
[native canary](https://github.com/edithatogo/repository-standards/actions/runs/52590225117/job/162729500866)
and [privacy gate](https://github.com/edithatogo/repository-standards/actions/runs/52590225194/job/162729503255)
failed with two detected, zero reviewed and two blocking `generic-api-key`
occurrences at line 302 of this review's JSON record. The original logs remain
failed, with SHA-256 values
`d1c99582eb96ef60181753608d515ffc17f26adda6bd0c43e65120662a30264a` and
`af8b56f7a227e89398a5b05622fa135d47dbad649df766d277ace9fbf73121fe`.

The matched field identified the unchanged scanner source. Recomputing SHA-256
from the exact 25,770 public bytes of
[`scripts/secrets_scan.py`](https://github.com/edithatogo/repository-standards/blob/cca3690b1301ed76f9af21768a6bb32a7779d4ba/scripts/secrets_scan.py),
Git blob `67448ce9b633dbc1ab01bb9dad6d1fbe062d446d`, reproduces that source
identity. The matched-value SHA-256 is
`3d3c82ec0392e4005bdfe6f129b44ca3525c79cc513065a6ad41ce40b0262a4e`.
Only the original candidate's exact commit/path/rule/line/value-digest identity
is admitted. The old temporary merge receives no admission. Current control
metadata uses explicit `sha256:` content identifiers; decoding each of the
eight values yields its unchanged source digest.

The enrolled Python security artifact `18174655389`, from
[run 52590225239](https://github.com/edithatogo/repository-standards/actions/runs/52590225239),
reported 62 `python_crypto_rule-hash-sha1` occurrences, with 60 already
reviewed. The two added calls were this module's hand-built Git blob
calculations. The correction reuses the existing Git helpers with
`hash-object` on temporary source bytes. It adds no security-rule exemption
or reviewed-security admission. The archive and all three report members
were independently hash-checked; source AST inspection confirms both added
manual calls are gone. That inspection is distinct from a fresh hosted
security-engine result.

The original **450-entry, 311,283-byte** proposal and its observations above
remain historical evidence. Adding the single original producer occurrence
would require 311,815 bytes. Additional whitespace-only compaction within
prior entries 24–52 produces **451 entries and 311,293 bytes**, three bytes
below the unchanged 304 KiB cap. All 450 preceding parsed values and their
order are exact; 421 preceding object texts remain byte-identical. Their
canonical prefix SHA-256 is
`602aa77e3707eac2f5b9809b32054a3e2ab3b914ade15bdbba19a2543c34aeeb`.
The corrected complete registry SHA-256 is
`4fcb24e2ab19e105aad180bf023b6a33fa13f137d35e25adff506e6f5ea4ea51`.

The test-first correction run executed six methods in 5.875 seconds, with
nine expected failures: eight untyped-control subcases and the missing
original producer admission. It had no errors or skips. After the correction,
the existing scanner, source-review and line-exact registry suites passed
**54 tests in 33.651 seconds**, with no failures or skips. These local native
tests use Python 3.14.11 and the same verified Gitleaks 8.30.1 executable.
The original candidate range changed from 1/0/1 to 1/1/0
(detected/reviewed/blocking); the old temporary merge changed from 2/0/2 to
2/1/1 and remains blocked. The sanitized record binds these retained receipts.

An isolated local Git projection of the complete corrected tree, including
all five owned paths, produced these native smoke observations. An orphan
snapshot checks all tracked current content; the parented projection preserves
the candidate's complete ancestry without unrelated branch refs.

| Scope | Detected | Reviewed | Blocking | Exit |
| --- | ---: | ---: | ---: | ---: |
| All tracked current content | 0 | 0 | 0 | 0 |
| Submitted range from the received base | 1 | 1 | 0 | 0 |
| Complete candidate ancestry | 2 | 1 | 1 | 1 |
| Unchanged received-base ancestry | 1 | 0 | 1 | 1 |

The complete-history finding predates this package: commit
`926dade4ec7631547bb4b68dac75ac998d120d69`, path
`conductor/tracks/frontier_01_evidence_inventory_20261113/renovate-rollout-20261217.json`,
line 10394, rule `generic-api-key`. Its matched-value digest is
`0d871fad4b962aede65767010c860d6e5c9dff829438b7167e07830b6fae65ff`.
This bounded correction does not adjudicate or admit it. The matched value
was not disclosed, and complete-history cleanliness is not claimed. The
initial candidate and received-base smoke receipts have SHA-256 values
`1028e87ae09b9f34af7712a2be4f7fd0ef37636667afc0536966397d35c41922` and
`e27e1f362f4d17238cf2a3b1d48ed1a02ac2f75f036b82a9f5baa31f4e09e383`.
The final reconciled source requires a separately bound smoke receipt.

The first local preflight selected 67 paths because its default `origin/main`
was stale. The fixture-only Python environment lacked PyYAML and
fastjsonschema required by some of that already received work, so that attempt
failed and is retained. Re-running the unchanged documented preflight with
the actual immutable base,
`--base-ref 9668b9383fb2b6af8d76bbddc5c285ff2e686305`, selected this package's
five paths and passed all applicable checks in 2.7232 seconds. No dependencies,
tests or gates were changed to obtain that result. The independent 54-test
native run remains distinct from the preflight's isolated capability checks.

Fresh independent actual-diff review, all applicable hosted gates and ordinary
protected receiving remain required. The unrelated historical finding requires
its own source adjudication. No prior failed gate is reclassified as successful,
and no consumer, device or release qualification follows from this correction.


## Received prerequisite and coherent adoption — 30 December 2026

This dated section supersedes the earlier candidate/base/pending statements
for the current integration. Their measurements, failures and limitations
remain historical evidence. Fresh provider reads found current main
`a4e9b02632aab16a77fdea5474c763414588099a` and only this open PR #794, still
held at `c4425bf5cebf65abf546a12e7030696044e5b590`. Received #795, #796 and
#797 changes are preserved. Publication requires a fresh concurrency check.

The corrected c442 external privacy job still failed: its old externally
pinned c8ca guard detected one finding, reviewed none and blocked one. The
candidate-local canary's 1/1/0 result did not resolve that failure. Both original
decoded provider logs were recovered and their hashes verified; the structured
record binds them. Earlier local scratch logs lost during workspace reset
are not reconstructed or presented as newly verified execution receipts.

PR #797 separately received the original producer occurrence. Independent
verification bound final head `3a4626e1b586ea1f158ab23621fb222a26673715`, tested
merge `c2b6516589de4345654635907ed4d0acb3b7c4d8` and received a4e9 to tree
`102f71085a89789b07362d70ca6d7a3895945ae9`; all four originally reviewed file
byte identities matched. Its policy job executed 5,054 tests across 383 modules
with 152 skips and no failures, errors, crashes or timeouts. Its complete
candidate-local action used Python 3.15.1; its external c8ca action used
3.15.2. Each observed Gitleaks 0/0/0 and Presidio four selected/scanned files,
one advisory, zero blocking findings and zero skips. These executions belong
to #797, not this future candidate. The
[source-bound qualification record](../conductor/evidence/privacy-review-qualification-20261230.json)
links the original jobs and keeps this new external adoption pending.

Provider automatic receiving at 21:17:19 UTC on 29 December preceded successful
policy-coverage job `162817099411` completion at 21:17:27 and successful
image-control job completions at 21:21:11 (`162814789108`) and 21:22:59
(`162814789542`). Their control steps completed at 21:18:42 and 21:20:06,
respectively, each passing eight controls; those step times are distinct from
whole-job completion. This is not evidence that all additional checks finished
before receiving. The recorded account login does not distinguish human from
automation identity. PR-target startup failures and the subsequent independent
Starter catalogue failure on main remain scoped to their original runs.

### Received registry and bounded representation change

The new registry preserves the **449 received objects and their order**,
then appends the two unchanged GL consumer entries at zero-based indices
449 and 450. It has **451 entries and 311,296 bytes**, exactly the unchanged
304 KiB limit. The received 449-entry canonical prefix is
`sha256:a913b84c0dada7aa03afeddb2230b599d3be1dc4ce996bf0940c1271ec6ce490`.
The historical 450-entry candidate is still tested by reconstructing its
448-entry prefix plus `entries[449:451]`, retaining its earlier digest.

The first separator-only capacity attempt failed its assertion before any
production-source change: it would require 312,229 bytes, 933 over the limit.
Its observed tool output is retained as a documented failure, not a fabricated
standalone log. The final representation removes 51 unquoted whitespace bytes
from 47 old separator spans and 933 from old objects: 18 each in entries 1–51
and 15 in entry 52. All 449 parsed values, ordering, quoted string tokens and
escape bytes remain exact; 397 received object texts are byte-identical. The
two appended object texts match c442 exactly. The current raw digest is
`sha256:d389ac993ad61f86fce6ec48b081044410752257df054d8c4e2dff87f22f8d69`.

This differs from #797's historical preservation of every prior raw object
text. The exact 449-entry received bytes remain available at immutable a4e9.
Only the minimum necessary unquoted whitespace is removed; no rationale,
identity, rule, admission coordinate, threshold or registry limit is changed.

### Active contracts, local execution and remaining receiving gates

The workflow, identical managed template, manifest and assurance-control
registry now coherently reference received a4e9. Current runtime comments,
the privacy specification and top-level metadata describe the actual 3.15.1
implementation. Dated 3.15.2 history, old rollout counts and the complete
16 December qualification file remain intact. The new qualification record
separates the received source's canary from this still-pending external action
execution; it does not refresh estate-wide execution claims.

Test-first checks produced two expected failures before integration. With the
new prefix and coherent pin, **20 focused tests** passed. A separate native
suite passed **57 tests**, including the original GL and producer-source
canaries and all scanner/admission boundaries. Both green runs used an isolated
Python 3.15.1 environment, hash-verified approved policy dependencies and
Gitleaks 8.30.1; neither had failures, errors or skips. These are local results.
The unchanged generic registry-integrity test verifies the active contracts.

The external frozen review packet binds exact-base preflight and current-content,
submitted-range and complete-ancestry scans to their actual tree. The pre-existing
F01 historical finding remains unadmitted and separately owned; no complete-history
cleanliness is claimed. Independent actual-diff review, fresh hosted external
action/canary/policy/security checks, normal protected receiving and verified
consumer adoption remain required. Scanner, installer, runtime implementation,
locks, security admissions and operational device behavior are unchanged.

## Maintained dependency prerequisite received — 30 December 2026

The previous #794 candidate, `663c0f6b9af25f4ba0d064638f049c85c6eadee8`,
was tested as merge `7a07ed82e86bbbdf43f3dba88965e86e0c33c6a8`, tree
`940c5939c08574cb3c1856f56cd5a97d155abf79`. Both the externally pinned a4e9
action and candidate-local complete action passed: Gitleaks 1/1/0, Presidio
13 selected and scanned files, one advisory, zero blocking findings and no
skips. Policy passed 5,060 selected tests across 384 modules, with 154 explicit
capability skips and no failures. These results supersede only that candidate's
earlier pending execution statements.

Its [Conductor audit failed](https://github.com/edithatogo/repository-standards/actions/runs/52632327844/job/162873571517)
after strict configuration and 27 passing native contracts. The received
Renovate 45.38.0 / tar 8.1.5 graph still triggered GHSA-2h56-6pjq-xv8m; the audit
floor was not changed. Two zero-job startup failures and one contradictory
shell-job status/conclusion record are preserved, not recast as passes.

The separate [PR #798](https://github.com/edithatogo/repository-standards/pull/798)
received official Renovate 45.59.1 with its declared tar 8.1.12 graph at
`28ce70a9c7a89667e36181a13911ef3fac4e0dfc`. Reviewed head
`17048deb2746ff3836c6edd5588601ec97bdd5a8`, actual tested merge
`bd79257b3fa44e384668257f08cbc0e1eeae346c` and received commit share tree
`3449d1d28e139176eb2463fe14ebc7f10bcbadc6`. Its unchanged audit reports zero
vulnerabilities and all 27 native contracts pass. The original failures remain
failed; the distinct Starter private-tar monitor has not been repaired by this
validation-tool update.
The original pre-ready qualification snapshot had ten workflows and one zero-job
startup failure. After readiness at 23:38:01 UTC, run `52638420018` failed to
start at 23:38:03 with zero jobs; merge followed at 23:38:14. Both unexplained
startup failures remain recorded separately from the successful executed checks.

All 12 received maintenance paths are carried forward unchanged. The 451-entry
registry, exact scanner/source tests, workflow/template pin and action source
retain their reviewed bytes. The current changes only reconcile these execution
and receiving records against the new base. The same 304 KiB cap and all
privacy/security rules and historical admissions remain unchanged.

The [qualification record](../conductor/evidence/privacy-review-qualification-20261230.json)
separates the successful superseded privacy execution, failed Conductor gate,
received maintenance prerequisite and pending new-head checks. Independent
review, exact-base preflight, fresh hosted qualification and ordinary protected
receiving remain required for this integration. Full-history cleanliness,
consumer acceptance, device operation and production support remain unclaimed.
