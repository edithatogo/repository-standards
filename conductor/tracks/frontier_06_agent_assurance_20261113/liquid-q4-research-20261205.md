# Owner-authorised local Liquid Q4_0 research experiment — 5 December 2026

Refs [#192](https://github.com/edithatogo/repository-standards/issues/192),
[#305](https://github.com/edithatogo/repository-standards/pull/305),
[#307](https://github.com/edithatogo/repository-standards/pull/307),
[#308](https://github.com/edithatogo/repository-standards/pull/308) and
[#310](https://github.com/edithatogo/repository-standards/pull/310).

Owner direction on 5 December: maintenance of the owner's research work
is research and the owner directs use of the model. Record this use-specific
owner determination, not independent legal advice or commercial/institutional
licence clearance. The pinned Liquid LFM Open License v1.0 remains applicable.
Only the frozen public synthetic maintenance cohort is in this experiment.
No patient, staff, institutional, private repository, credential or live PR
input; no paid/hosted inference. Do not lift #260's routine-inference hold,
admit a champion, grant a model a tool, or enable live maintenance/writes.

This diagnostic stack is based on #308's exact source and receives the
five exact #305 merged source/test/document blobs from
`76e91844da9eeeacd773c045b7b27b0989528cd6`.
Receive #307/#308 through their own gates and reconcile to current main
before integrating this source; no duplicate main delivery or bypass of
independent review. Hosted RED on test-only head
`414bc647f1efcee355aaa71bb6f9ec6d798c6567`,
[policy job 145660482208](https://github.com/edithatogo/repository-standards/actions/runs/47515649467/job/145660482208):
expected missing-module error. Full fresh checks and actual execution
receipt required; do not infer a positive result from source.

## Fixed experiment

- Single publisher Q4_0 GGUF revision and existing Q4/runtime SHA-256
  manifest. Anonymous allowlisted HTTPS download; fixed 1,049,617,728
  weight bytes and 22,686,210 archive bytes. No retained cache, weight
  publication or runtime archive upload.
- Reuse #306 offline snapshot verification and #308 static ELF inventory.
  Inspect before extraction, use Python tar data filter into exclusive
  temporary staging, compare regular file hashes/size and link targets,
  exact tree and server identity; read-only mounts, cleanup on completion.
- Official Python 3.12.16 Bookworm full amd64 image from
  [Docker Library repo-info](https://github.com/docker-library/repo-info/blob/master/repos/python/remote/3.12-bookworm.md),
  platform manifest sha256:1e779b7cd34cfa31225685e16e8a09af62eebdc4901ad95e9858c4764338b596,
  config sha256:e42e087de056a377bf5a86d7232f81772108ed6a277ec716e7903617be331eb1.
  Unlike the earlier slim probe image, this includes the GCC and OpenSSL
  runtime dependency family; actual eight libraries and required version
  definitions must still be checked. No apt/pip install in the experiment.
- Fresh ordinary public GitHub Ubuntu CPU runner; one specific same-repo
  research branch and explicit label, no schedule or ordinary push/PR run.
  No repository token or secret is supplied to the model container.
  Exact image and container inspection, UID/GID65534, no network except
  loopback, readonly root and three readonly staged mounts, no capabilities,
  seccomp/no-new-privileges, 6GiB memory/no swap, 3 CPU, 128 PIDs,
  noexec scratch, no host/Docker socket. Verify these controls in-container
  before library/asset checks and the workload-specific loader --list.
  Only execute the verified pinned server in this isolated container.
- Native loopback /v1/systemone, alias liquid-d1-q4-research, CPU 3 threads,
  context/batch 8192, one slot, zero GPU layers. Bound startup to 120s,
  research requests to 420s and 32 exact bodies; no automatic retry,
  stop on three consecutive invalid/unavailable/refused responses.
  Reuse #305's normal/reversed request bytes and strict response parser
  and existing paired diagnostic. Record elapsed timings, reported tokens,
  probabilities, raw response/request digests, error/missing counts and
  cgroup peak; no raw logs, weights or prompts in artifacts. Terminate
  and reap server; remove and verify absence of owned container and local
  temporary snapshot. No inference for live work and no policy authority.
- Results remain public author-constructed development diagnostics,
  not independent research ground truth or operational safety evidence.
  Base library version labels and loader list do not establish complete
  plugin/ISA/ABI compatibility, independent provenance or runtime admission.

The only enablement is the one-shot research label on this branch. No
provider key, paid route, default maintenance fallback or scheduled run.
Record actual failures as holds, not successful inference.

## Actual research receipt and receiving reconciliation

The owner-authorised [run 47516195315](https://github.com/edithatogo/repository-standards/actions/runs/47516195315)
completed on tested merge `b169cf01e8dcc827e3099729f5468be50f558679` /
head `4f60772d38f0ecf25ecb5adc8d4a37d3f70cb0e0`. Artifact 15931076767
(10,379 bytes) was independently checksum-verified:
`3e97461d904babef9e979db61f09b483af7b4542116d388b151c909827dbf3cf`.
Exact model/runtime bytes, 8 base libraries and 50 library-version
requirements, isolated loader, 13 in-container controls, server reap,
container and temporary asset removal passed. All 32 responses valid;
16/16 distinct synthetic cases correct in both order arms at .50,
zero observed unsafe accepts among 8 unsafe cases per arm, no order
flips; Brier .01665/.01652. Median request 909 ms, peak 1.08 GiB.
Zero paid calls. These are author-constructed development diagnostics,
not independently adjudicated or live maintenance qualification.
Full policy 47516162109: 1,577 pass/39 existing skips.
The one-shot label was removed. See #192 comment 7437490694.

#310 was merged into this stack at
`c8db9c81505a89ed07cd3d254dfc0b50970135d7`; the new stack head
passed policy 47519478017, privacy, Actions lint and archive canary.
Retarget #308 to main, which has since received #305, #311 and a
separate security-lock change. All five overlapping #305 blobs were
compared and match current main verbatim. #307 archive increment is
included by ancestry, not a separate delivery. No source change to
the actual measured model, runtime, probe or fixture in this receipt
append. Fresh combined-head policy and archive observation/review
required. No promotion, routine inference, paid route, live input
or writer authorization; #260 remains held. Follow-on reference
benchmark will use existing deterministic maintenance functions as
an oracle, separately from model outputs and independent human
adjudication, with new source/fixture identities.
