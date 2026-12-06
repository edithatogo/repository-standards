# Fixed uv regeneration and isolated locked verification — 6 December 2026

Refs #192/#24/#323/#19. F03/F04/F05/F07. Receiving base
30126368cb27aa3ff249399440baf1857ed22e6c. #351 is received; disjoint F07 and privacy work is preserved.
The receiving [npm canary](https://github.com/edithatogo/repository-standards/actions/runs/47637916117)
passed. Downloaded artifact 15982577405 matches SHA-256
5fc49d396d48d0afbe948a6006b5c80571c86b32e6644fef12ebf2985c9193fe.
Node 24.22.3/npm 11.19.1, all ten task and thirteen isolation controls,
verified cleanup and source binding. Fixed fixture only; no consumer
suite or operational authority.

## uv increment

Extend the existing closed F04 profile selector to one additional fixed,
source-owned checker, using the same pinned Python 3.15.2 image,
read-only mounts, no network, nonroot, capability, seccomp, PID/memory/
swap/CPU and scratch constraints. No arbitrary command selection or
new executor, writer, queue, scheduler or credential. Use uv 0.10.0 as
a frozen comparator because that exact local binary was available; do
not claim it is the newest version or production-approved tooling.

Acquire only the exact published Linux x86-64 uv wheel (PyPI
https://pypi.org/project/uv/0.10.0/), bounded download with no execution
or redirects, independently verify archive SHA-256
82b46db718763bf742e986ebbc7a30ca33648957a0dcad34382970b992f5e900.
Read only the named uv wheel member; require its exact locally observed
binary size and SHA-256 before materialization. The binary and invented
dependency wheels bind the exact flat Git tree, manifest, immutable
source and toolchain. Only the fixed uv file is executable in the
read-only candidate mount. Actual archive-member layout/byte agreement
has not been verified locally; a mismatch must fail closed.

Use deterministic pure-Python fixture wheels for versions 1 and 2.
Require stale --locked refusal, two independently generated matching
locks, offline missing-version refusal, fresh --locked install with
no-build/no-install-project/no-index/no-cache/no Python downloads,
exact manifest and wheel bytes, and positive/negative independent
assertions of installed module and distribution version. Do not use
--frozen alone for freshness (it bypasses the lock freshness check).
Local-wheel lock entries need not include content hashes; separately
verify wheel identities. No third-party consumer execution.

Local RED missing module; four contract methods GREEN, rerun this turn
on exact source/test bytes, compileall, Python 3.13.5. Previous actual
local uv 0.10.0 (binary SHA-256
0f5df130fecf3c712e7c67fe1ea635b1d0a8d468242f8caaf4d364ecf31e04e8)
passed all nine task controls, lock SHA-256
81c8fe078aba131027e13deef68ac8fbefb33561abce41293b5e6f780398b4ac.
Source/test Git blobs 6cd924a0f7da750827a80625132033d55b3a341e and
684f6016316788afea44f6653776094d9ac08cfd. Docker unavailable, published
wheel download failed locally; four additional shared supervisor protocol
tests and actual pinned native hosted container are outstanding. Preserve
previous npm and Python receipt archive formats; separate uv artifact.
No new source/consumer permission or production lock regeneration.

## Unqualified remote transaction

Actual receiving [run 47637915853](https://github.com/edithatogo/repository-standards/actions/runs/47637915853)
failed repeat_apply_rejected. Artifact 15981874145 independently verified
SHA-256 75badd8e941d736e5a64bf4b7fcb268a00db685f04acded17f5bba410fd7dfc4.
Fresh namespace creation and candidate application passed; repeated
update rejected and cleanup verified. HTTP 200 unrecognized GraphQL
envelope, type/path mismatch. No proven stale expected-OID rejection,
no later compensation/stale-base qualification. This is consistent with
the prior recorded failure, not a new reason to loosen the verifier or
retry a mutation. Preserve #24 writer hold and independently resolve
provider behavior before qualification. No actual production consumer
execution, writer, admission or paid inference in this increment.

## First hosted failure and diagnostic correction

PR #355 exact head 88a2c231: [run 47640118478](https://github.com/edithatogo/repository-standards/actions/runs/47640118478/job/146052347523)
passed the existing Python and npm native checks and all eight new uv
unit/protocol methods. Published wheel download and SHA-256 check passed.
The uv native step exited 2 after 1.34 seconds. Downloaded artifact
15983433717 matches SHA-256 7c4894ad24b011201af077c3967a77e0e23b707116affcff0ee313e19f071505.
The original report records only uv_synthetic_qualification_failed; the
actual failing stage is not yet established. Preserve the original
receipt and do not infer the binary or isolation was qualified.

Local regression: three errors for missing diagnostic behaviour and
one false acceptance of a failure-marked observation. Seven focused
tests now pass, compileall, Python 3.13.5. A bound failed observation
must have only false task checks, no asserted toolchain or lock digest,
and an explicit fixed failure code; control failures never execute uv.
The existing supervisor retains verified source/container identity and
cleanup for these failed observations but never marks them accepted.
Host report records the failed stage and only allowlisted codes; unknown
errors remain generic, no raw command/provider output. Existing Python
and npm report schemas are unchanged. Additional protocol negative test
awaits hosted validation. Source/test blobs checked against locally
tested bytes. Fresh hosted exact-head suite, independent review and native
execution remain required.

## Mounted checker startup correction

Receiving candidate d4e3c451, [run 47640836414](https://github.com/edithatogo/repository-standards/actions/runs/47640836414/job/146054611633):
Python/npm checks and uv profile tests passed; native uv still failed.
Downloaded artifact 15983574194 SHA-256
bec8ae54572b99d48496f6c5c777d4109994dd0b24a89cb4ff4be74650716b27
matches published digest. Source binding and exact wheel and extracted
binary SHA-256 passed. Stage container_execution, failure process_unavailable.

The source-owned Python checker is mounted at /check.py, so pathlib's
parents[1] lookup fails at module load (only one ancestor). Local RED
reproduced IndexError: 1 by executing the exact module initialization
with __file__=/check.py and a non-main module identity. Change to
parent.parent, which is valid at root and unchanged for host checkout
layout. GREEN all eight focused tests, compileall, Python 3.13.5.
Exact source/test blobs ec5ce044d43cbfe19190fa2416f7286eb6a068e6 and
39431c749e6751481f85c137c80ab7550299a4fd. Fresh native hosted execution
must demonstrate that this corrects the receiving failure; no Docker
pass inferred. Reconciled disjoint F02 #356 main c7b12a8ffbbba167188d543daf16968656f4c4ed.

## Successful native uv qualification on reviewed candidate

Exact source head 76945bc7 with tested merge
ad05590e8da01c02210adf03ab20bbe4c0c365e4:
[hosted run 47641386046](https://github.com/edithatogo/repository-standards/actions/runs/47641386046)
passed the complete Python/npm/uv qualification workflow. Independently
downloaded artifact 15984595575 (2,277 bytes) matched SHA-256
5e56fdf45fb451a5c1af85f605bcf33c9a8d244175da5ed8963c9cb828fe9b0a.
Python 3.15.2 / uv 0.10.0, all nine task checks and thirteen containment
controls true, container configuration/cleanup and before/after source
binding verified, exact wheel and binary digests matched. Regenerated
lockfile SHA-256 81c8fe078aba131027e13deef68ac8fbefb33561abce41293b5e6f780398b4ac
matches the earlier local experiment. The root-mount import correction
thus passed native hosted qualification. All authority and general
consumer suite flags remain false. This is PR test evidence, not a
receiving-main result. Fresh protected qualification required after
disjoint F07 #357 main 3325f4911ecbcfaa1a8b3ee0fe7c457f2862e806; no claim of merge.


## Actual receiving qualification — 6 December

[#355](https://github.com/edithatogo/repository-standards/pull/355) merged
at `e6b2826a102e85d261967fe75f661f087eacfa6f` after exact-head
`436702942e96ca11aabe5c1f7a5dd60adcacbc9f` passed independent review
and the hosted [policy job 146075291300](https://github.com/edithatogo/repository-standards/actions/runs/47647373285/job/146075291300):
1,999 selected, 1,960 passed, 39 existing capability skips.
All seven owned source/test/workflow/Conductor blobs match receiving main.
The actual [receiving workflow 47647713197](https://github.com/edithatogo/repository-standards/actions/runs/47647713197)
passed. Downloaded artifact 15987280838 (2,278 bytes, sole
merge-uv-lockfile-canary.json, ZIP CRC passed) independently matches
SHA-256 `50707f5be7d5410a648f120d3b3ab91d7bc85a3e84d8782e689728469fe83bb4`.
The receipt binds the exact receiving revision, source before/after,
Python 3.15.2/uv 0.10.0, nine task and thirteen isolation controls,
container configuration and cleanup; all true. Regenerated lock digest
`81c8fe078aba131027e13deef68ac8fbefb33561abce41293b5e6f780398b4ac`.
General sandbox, consumer suite, evidence authentication and execution
authorization flags remain false. See [#192](https://github.com/edithatogo/repository-standards/issues/192#issuecomment-7457175207).
No promotion or general lock regeneration admission.
