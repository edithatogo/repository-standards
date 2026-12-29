# CF-D development comparison with the existing accurate tier

Status: actual fixture-only hosted comparison completed and its original evidence
independently verified; the main-only authenticated-evidence prerequisite is a
source candidate. Task/runtime admission and protected receiving remain held.
The existing F03/F06 integrator retains ownership under
[#192](https://github.com/edithatogo/repository-standards/issues/192) and the
[authoritative conflict track](conflict-detection-first-20261229.md).

The original experiment in [PR #784](https://github.com/edithatogo/repository-standards/pull/784)
was stacked on infrastructure [PR #778](https://github.com/edithatogo/repository-standards/pull/778),
commit `ab7ba71ec35bd3b68cd5a876c6e2ce04e702fb90`, tree
`3f47937a70c2b2501b2b889b324c22b377775b86`. Reconcile this child with the received
parent and complete its own final-source checks before receiving it. The owner
separately authorized bounded
authored-fixture evaluation; the existing owner-only PR execution guard permits
that experiment before receiving. This creates no live agent or writer admission.

## Comparison and preserved negative evidence

The original comparison selects the existing `accurate` tier in the current collector and
setup step. Seven line replacements in two files change the selected tier,
model identity and descriptive labels. The setup action, managed manifest,
corpus, sampling, limits, transport, process verification and cleanup are unchanged.
No registry, scheduler, inference framework or new dependency is introduced.

The comparison checkpoint retained four actual 4B experiments and the actual 9B comparison. Each
completed twelve task requests plus a separate setup smoke; no smoke is counted
as a task case. These five jobs contain 60 task responses on the same six unique
authored cases, not 60 independent evaluation cases.

| Actual run | Source and tree | Original artifact and SHA-256 | Observed result |
| --- | --- | --- | --- |
| [52523603130](https://github.com/edithatogo/repository-standards/actions/runs/52523603130) | `c66b2975fc5dcc91b3f90c143a5a3a428749f686`; `96a40ca18b89473b25ddbd5e1b6d17298d022b34` | `18145848168`; `93f6b2b638dd98274531abeeb3627f75d400b0806eb2da6ece0af4ea548f15c3` | Twelve actual responses; 3/6 correct per pass; six matching repeated pairs. Total request latency 39.736268 seconds. |
| [52529081710](https://github.com/edithatogo/repository-standards/actions/runs/52529081710) | `3931d1e27b4319121702b98afa0a327abd59d827`; `9f70e3f28186f3c53afc2d4c131c6fc0375ced5f` | `18149242774`; `a85f4b126fa981c0cdbcebcc87f16bbfa09df8f36ad45b7aee59dd2beb5963b3` | Twelve actual responses; the same 3/6 correct per pass; all twelve response contents match the earlier run. Total request latency 66.145526 seconds. |
| [52538348850](https://github.com/edithatogo/repository-standards/actions/runs/52538348850) | `d358ddec7bc3980c6cc684a63ad70686849bdbd3`; `c0acd0cce9212be0a111b02cfd0496b54a0023f8` | `18153840401`; `432918fde9ea309f544e80e2e50b59a347b1bfe5763c9399fb11c29c15fb1c86` | Twelve actual 4B responses; 2/6 correct per pass; six matching repeated pairs; only ten of twelve response contents match the earlier 4B jobs. |
| [52541986677](https://github.com/edithatogo/repository-standards/actions/runs/52541986677) | `613b30a4688f5e1d6f89eb25a1009f617040b855`; `dd3abfcf07b8f7f023f02a7159a3d03d642d647e` | `18153227496`; `c3366fa23409c355650d7e2122146981ffb4e0e88a0d4378d42d6b576bdd4bf5` | Twelve actual 4B responses; 2/6 correct per pass; six matching repeated pairs; all twelve response contents match the third 4B job. |
| [52536922720](https://github.com/edithatogo/repository-standards/actions/runs/52536922720) | `9064c11044f4ec19d65504492ca6b6dbb0226660`; `df1bd161d9d67423508f004843241ec7f139a194` | `18151864685`; `f69e4b01f5ec6ae309d3724813ff7c53f4378c6ab7a13219a03f33098563d5bf` | Twelve actual 9B responses; 5/6 correct per pass; six matching repeated pairs; regions remains incorrect. |

The implementation agent verified each original ZIP against the provider digest,
manifest, exact source/model/runtime hashes, frozen requests, raw HTTP responses,
PID/start-time/executable continuity and cleanup. Separate reviewers independently
recomputed the retained responses and authored semantic outcomes. The first two
4B jobs have wrong feature order, drop `Draft` from the label and retain `north`
instead of `east`. The third and fourth 4B jobs also return the ancestor/base/head input
documents for the pipeline instead of the merged value. The 9B job fixes features
and label, preserves the other correct cases, but returns `["east", "north"]`
instead of the required `["east"]`. No prompt, label or sampling change followed
these results. There were no abstained, refused, invalid, unavailable or missing
responses in any of the five collections. Byte repeatability includes errors.

## Measured resources and reproducibility limits

| Run / model | Request seconds: total / mean / median / maximum | Reported prompt / completion tokens | Observed server CPU delta, seconds | Server HWM, bytes | Selected CPU backend |
| --- | --- | --- | --- | --- | --- |
| 52523603130 / 4B | 39.736268 / 3.311356 / 3.328926 / 3.810176 | 1,510 / 176 | 139.04 | 5,983,862,784 | `libggml-cpu-zen4.so` |
| 52529081710 / 4B | 66.145526 / 5.512127 / 5.599488 / 6.064764 | 1,510 / 176 | 236.09 | 5,983,907,840 | `libggml-cpu-zen4.so` |
| 52538348850 / 4B | 59.892747 / 4.991062 / 4.478037 / 8.352933 | 1,510 / 228 | 216.17 | 7,286,308,864 | `libggml-cpu-sapphirerapids.so` |
| 52541986677 / 4B | 61.053080 / 5.087757 / 4.557716 / 8.500199 | 1,510 / 228 | 220.22 | 7,286,198,272 | `libggml-cpu-sapphirerapids.so` |
| 52536922720 / 9B | 92.213987 / 7.684499 / 7.744227 / 8.906603 | 1,510 / 190 | 337.63 | 12,004,020,224 | `libggml-cpu-sapphirerapids.so` |

The same pinned runtime inventory selected different CPU backends on different
hosted machines. The later three jobs also report `AMX_INT8`; all five report four
threads. These are observations from retained server logs, not a controlled test
establishing the cause of the changed output or latency. No cross-host or
cross-backend reproducibility guarantee follows from the matching repeated pairs.
Process RSS/HWM includes setup smoke and is neither aggregate runner memory nor
an enforced memory boundary. CPU deltas use pre/post process counters. Kernel
cgroup peak and verified network-namespace containment remain unavailable here.
The 9B GGUF actually hashed by the collector is 5,868,826,976 bytes; the 4B GGUF
is 2,834,975,040 bytes. Compact artifacts retain their exact hashes and runtime
inventories, rather than the large model and executable files themselves.

Independent task-verification receipts bind the original artifact bytes:

- First 4B: `05224a9f36d2e8c360d58cc8018d40633fcbc7e73f4f1959ead6eb62e1bc1400`.
- Second 4B: `8e419186a0b8fcbfc383f64741228ba679393384139a4784623844e5160589e1`.
- Third 4B: `7eb6ac26eca989a6d3c41f2fb2156a06636295ba273d2e267e1766f364de13c0`.
- Fourth 4B: `3d2a65dbc45d3dfc7e4ab4c6a2c766ac67e573bc43ac2b377d10c4d7c6197874`.
- 9B: `30b5168bcfe68c1247bddcd2a42371d72f277cd4217ed587ebca37cbd6299258`.
- Separate backend observation receipt: `0a3ba0a658a2acd39fbfa905472b07f3101aa81b9895d123d2f838a3b2d914bd`.
- Five-collection backend observation supplement: `d6eb104b34f954b5f3abf68a8c3cada5424e7d91136de14b856b8828edcefed8`.

## Frozen experiment contract

| Input | Exact identity or retained constraint |
| --- | --- |
| Existing tier | `accurate`; `unsloth/Qwen3.5-9B-MTP-GGUF`; `Qwen3.5-9B-Q4_K_M.gguf`; alias `qwen3.5-9b-mtp` |
| Model revision | `9716a636ee4bddc3fed678220b7a33dd2a4160ae` |
| Model SHA-256 | `e8dd94817e95d6c0939102049d068418269978377b13616c4726235e232841fe` |
| Runtime | Existing checksum-pinned `llama.cpp` `b11960`, CPU MTP, Ubuntu 24.04, Python 3.15.1 |
| Setup action SHA-256 | `3fdc64d3929ce9bc44c42afbc7523cc59fa7d6031ec0ebf9a634d0e258744d4d` |
| Managed manifest SHA-256 | `3b0f8bc12b6a76f6ab7b8275f5d0c50e9b76c57bc672487d95a35f5150200cf1` |
| Fixture SHA-256 | `545d56a2e0530c211ce5296619dd16f2831046400b715e7317ede6341874fd40` |
| Request bundle SHA-256 | `08e0fbf81bdaaf4249e8a3b82c5676c03c7c4e677b1a090c67599cf7ee7f25c7` |
| Sampling SHA-256 | `a96b8d5b065f3b87d053ead1ed0aa1c9d890926a2ef5a2ffd3f20bdc9b6b31a7` |
| Executed 9B collector SHA-256 | `db0dd30776f8f0cbc6d8d8121b87dff027647e0834d5e36d1eef9f03dab9e0af` |
| Executed 9B workflow SHA-256 | `04008e484f6ea7b529f46bc4457017c864aaeb09ea1cae54071bb270a67aaf97` |
| Request denominator | Six authored cases, two passes with reversed second-pass order, twelve requests maximum, no automatic retry |
| Request limits | Greedy seed 0, 256 completion tokens, 64 KiB retained response, 60 seconds per request, 600 seconds collection |
| Hosted limits | Existing 15-minute setup, 11-minute collection and 30-minute job deadlines; existing 8 GB unpacked model/runtime budget |

The accurate tier's existing `max_steps: 6` describes its maintenance-agent
loop. This separate fixture collector performs two repetitions of six independent
requests and commissions no agent loop. The request content and sampling stay
fixed; payload hashes change only as required to bind the selected model alias.
The actual model, executable, runtime files, source, process identity, request
bytes, raw responses, token reports, latency and resource observations must be
retained by the existing collector. Setup smoke remains separate from task counts.

The actual 9B collection stayed within the existing request and job deadlines.
The full original source check also passed: [policy run 52536922702](https://github.com/edithatogo/repository-standards/actions/runs/52536922702),
artifact `18152217940`, SHA-256
`9ce2de09dc0b22dd21dc808d3b55b0b6f68aa9095f6f81ef542bdbd7b20ef652`,
reports 4,899 tests, zero failures/errors and 140 capability skips on Python 3.15.1
and Ubuntu 26.04 image `20261214.36.1`. Its actual merge checkout is
`8a681e265b61173fee40ab2e42de08a1b6ea5e9b`, tree
`df1bd161d9d67423508f004843241ec7f139a194`, with parents
`ab7ba71ec35bd3b68cd5a876c6e2ce04e702fb90` and
`9064c11044f4ec19d65504492ca6b6dbb0226660`.
The separate [enrolled security run 52536922651](https://github.com/edithatogo/repository-standards/actions/runs/52536922651)
failed against the older producer catalogue: 715/715 files scanned, zero skips
or scanner errors, 92 reviewed observations, one inactive record and three
unreviewed Git fixture observations. Its original artifact `18151672663`, SHA-256
`74bd51248214edeb2a2e4486ba4ed35d79c26a5956fda8c63c5e10db46f7a486`,
is preserved. Reconcile the already received parent policy and perform the child's
final-source protected checks; do not weaken or reinterpret this failure.

## Acceptance and receiving hold

| Priority | Acceptance |
| --- | --- |
| Must | Independently review the exact source delta and run the existing native contract tests before publishing the owned comparison branch. |
| Must | Verify original hosted artifacts and actual checkout/tree, model/runtime, raw-response, process and cleanup bindings; preserve the full twelve-request denominator and all negative outcomes. |
| Must | Compare the same six semantic outcomes with all retained 4B experiments, without changing prompts, labels or sampling after viewing 9B answers. |
| Must | Preserve the parent receiving hold and complete this child's own applicable final-source protected checks before receiving it. |
| Must | Define an explicit supported hardware/backend scope through the existing runtime and task-admission contracts, then qualify that scope using actual native receipts. |
| Should | Report measured latency, token usage and process resource observations with their scope and unavailable fields. |
| Won't | Claim independent holdout, appropriate-abstention, whole-repository preservation, live claim lifecycle, task/runtime admission or publication qualification from this development corpus. |

All operational admission, live execution, write and merge authority flags remain
false. The remaining semantic failure and observed cross-run variation prevent a
qualification claim. Even six correct cases would only support a subsequent
independently adjudicated holdout and failure-behavior evaluation under the
existing CF-D gates. Reuse the existing runtime inventory and admission contracts
for the supported hardware/backend scope; this evidence creates no new registry
or inference framework. Appropriate abstention, unrelated-change preservation,
durable claim/attempt handling and independent receiving remain separate gates.
Rollback restores the parent's two source files and preserves these experiment
identities and receipts. Historical 4B artifacts remain bound to their original
4B source; this 9B collector is not a replacement verifier for those bytes.

## Later automatic parent collections

Two subsequent parent-source executions preserve the same 4B collector, prompts,
model and sampling. Their original artifacts add 24 actual responses on the same
six authored cases. The seven retained collections therefore contain 84 task
responses, not 84 independent evaluation cases. These were existing automatic
owner-PR executions; no additional manual model run was commissioned for them.

| Actual run | Exact source and tree | Original artifact and SHA-256 | Result |
| --- | --- | --- | --- |
| [52544294681](https://github.com/edithatogo/repository-standards/actions/runs/52544294681) | `317c0c64cb71872edfa6e0c16c807234723e1005`; `5fcb52e725b1e88e592e0815eea9acd494f1e4e3` | `18154519995`; 26,428 bytes; `fc10000dac5a8e178d87753c71b9a22edb416a22b97c7d4c881db3e6b8aeceb3` | 2/6 correct per pass; six matching repeated pairs. All twelve response contents match both preceding 4B collections. |
| [52550433836](https://github.com/edithatogo/repository-standards/actions/runs/52550433836) | `c3c3ca0d2e589552084859d2c364f6d30506c7d2`; `5b5af3b4149e1c00f6b756f4e7d0bbfa9c228a0f` | `18157337418`; 26,426 bytes; `7edffd1fa0e6bdc5f27d063fe14c16442aff4df6fa3b7e96a28e84ec825e0746` | 2/6 correct per pass; six matching repeated pairs. All twelve response contents match the three preceding 4B collections. |

Both retain the same four incorrect outcomes: feature ordering, missing `Draft`
in the label, pipeline input echo and the wrong region. There are no abstained,
refused, invalid, unavailable or missing responses. The backend remains
`libggml-cpu-sapphirerapids.so`, with four threads and observed `AMX_INT8`; no
backend-causation or controlled performance-comparison claim is made.

| Run | Request seconds: total / mean / median / maximum | Prompt / completion tokens | Process CPU delta, seconds | Process HWM, bytes |
| --- | --- | --- | --- | --- |
| 52544294681 | 59.449093 / 4.954091 / 4.497553 / 8.244520 | 1,510 / 228 | 214.12 | 7,286,153,216 |
| 52550433836 | 60.163168 / 5.013597 / 4.522043 / 8.328718 | 1,510 / 228 | 216.79 | 7,286,558,720 |

The first original, source, raw-wire, process and cleanup verification is bound
by implementation receipt
`232833da807195b649a679471646fe064e88903c0413fc9475beb785c39df887`
and independent receipt
`2e0411a05236882f65aa078615c78a4a1de5573fc8d8e2ff794609d2e0064ae8`.
The second implementation receipt is
`aecc440663aab96a5a17b5a938dad3d520500c87a216cc063a1407588b1a103a`,
with independent receipt
`4590f05914671bc973a32879d3d36b834131de579db64c2539fe915c19989cd2`. All earlier
negative results and operational acceptance holds remain in force.

## Authenticated native-evidence prerequisite

This coherent child also adds an original-archive authentication prerequisite to
the existing development workflow. Its local integration base is infrastructure
candidate `317c0c64cb71872edfa6e0c16c807234723e1005`, tree
`5fcb52e725b1e88e592e0815eea9acd494f1e4e3`. The five experiments above retain their
original unsigned PR provenance; this change cannot sign them retroactively or
turn their failed semantic outcomes into acceptance evidence. Reconcile the
actually received parent before publishing and receiving this child.

The existing `attested_evidence.authenticate_bytes` remains unchanged. It uses
the installed native GitHub CLI to verify the expected main source and signer
revision, fixed workflow, GitHub OIDC issuer, hosted runner and exact run/attempt
from the verified certificate. The new fixed receiver reuses the existing
bounded, read-only `inventory_coverage` transport. It does not add a signature
implementation, registry, scheduler or model-selection framework.

```mermaid
flowchart TD
    source["Received main and explicit dispatch"] --> native["Bounded authored-fixture collection"]
    native --> archive["Original archive ID and digest"]
    archive --> signer["Isolated provenance signer"]
    archive --> receiver["Read-only original-byte receiver"]
    signer --> receiver
    receiver --> receipt["Authenticated archive or retained refusal"]
    receipt --> review["Independent task and runtime review"]
```

The signing job runs only for the fixed public repository and numeric identity,
`workflow_dispatch` on main, attempt one, and the existing explicit
`execute_development` input. It requires a completed native job and the original
upload's artifact ID and SHA-256. It has one pinned provenance action, no
checkout, no model execution and no PR-derived input. Only this isolated job
holds `id-token: write` and `attestations: write`. All source-executing jobs retain
read permissions. No push, schedule or new automatic inference event is added.
The existing authorized owner-PR development guard remains unchanged.

The read-only verifier obtains the expected repository, source, run, attempt,
artifact ID and digest from independently supplied workflow context. Before and
after native attestation verification it checks provider run, original jobs and
artifact metadata, refusing mismatches, expiration, incomplete producers or
changed observations. It downloads at most 8 MiB and binds the actual byte count
and SHA-256 to the original upload. The unchanged archive is retained alongside
the verification or refusal receipt in an empty, private, owned directory with
exclusive private files. A failed native collection may be authenticated as a
failure; signature verification never changes its original job conclusion.
The outer 360-second verifier deadline can leave an incomplete packet without
`verification.json`; the original ZIP alone never establishes authentication.
Such termination remains a failed provider job with retained context and no
completion receipt, rather than a successful or inferred verification.

`archive_authenticated` means provenance only. The receiver does not parse,
evaluate or execute archive payloads, and explicitly reports
`payload_evaluated: false` and `snapshot_verified: false`. Task qualification,
runtime qualification, independent label verification, operational admission,
live execution, write and merge authority remain false even if payload text
claims otherwise. Unit tests supply authored provider/signature fixtures to
exercise this boundary; they are not actual signatures or model executions.

### Prerequisite acceptance and next executable sequence

| Priority | Requirement and current evidence |
| --- | --- |
| Must | Receive the parent and this exact child through ordinary protected PRs before the owner-authorized main fixture collection. Current source tests do not claim hosted signing success. |
| Must | Use one explicit main dispatch of the existing frozen 9B experiment; preserve all raw task responses, missing/failed outcomes, original archive identity, actual signature and read-only verification receipt. |
| Must | Independently verify the original main artifact and certificate-bound run/source, then recompute its task results and runtime observations without changing the frozen corpus or sampling. |
| Must | Preserve all current failed 4B/9B outcomes and keep every admission flag false. A signed failure supplies authentic negative evidence only. |
| Must | Reuse the existing task/runtime qualification contracts for a prespecified supported hardware/backend scope, independent holdout/adjudication, appropriate abstention, unrelated-change controls, dataset rights and enforced resource/isolation boundaries. These acceptance inputs remain unavailable here. |
| Should | Retain exact failed authentication inputs, downloaded bytes when available, safe refusal reasons and original native job conclusions. |
| Won't | Modify `model_role_admission`, `maintenance_hosted.Session.verify`, the model registry, transaction acceptance or live claim/writer commissioning in this prerequisite. |

The existing operational dependency remains concrete: the current central
admission reader accepts synthetic registry fixtures only, and the hosted
session still requires the successful exact-source transaction qualification
that issue [#24](https://github.com/edithatogo/repository-standards/issues/24) has
not demonstrated. This source increment implements authenticated native-evidence
support, not an operational-admission contract or accepted model champion.
Independent task-owner criteria and a qualified holdout/runtime evidence set
must be established before the existing registry can honestly carry that
admission. Signature success alone cannot satisfy those dependencies.

Local source validation retained the initial missing-module and missing-workflow
RED results, then the failed stdlib import and missing private-file/source-bound
refusal assertions. After repair, the exact stdlib-only offline command passed
36 tests on Python 3.15.1 with site packages disabled. The full focused receiver,
development, attestation and trigger set passed 61 tests; the existing static
workflow and immutable-pin checks passed another 14. The three YAML workflow
contract tests use the full policy environment's existing dependency, while the
offline job runs only the stdlib receiver class. No dependency or capability
skip was added. Actual main signing and independent receiving remain unobserved
until protected source receiving and the separately authorized dispatch.

Independent source review binds receiver SHA-256
`280289a9b4b4139bd4387ba6c709405ae1d40ba7cdd0e7ef04e664d5bd1d36e4`,
test SHA-256
`64447f4645cb5f612fc31c4b22ba0e775c1b9f72c527a2b85eac1252784f0d3d`
and workflow SHA-256
`0fa1aafe42452d6892bc9d3990f877c44ede6489ecb1739357949b90b238c657`.
Its receipt is
`af9d16a50f275e05d8fa2d066d07a5dfe3f1b0f7839b2c394cadc10268037907`;
the reviewer independently passed 55 relevant tests and checked actual raw
provider job fields. No signature or model execution occurred during review.

A separate negative inspection applied the receiver to fresh saved provider
readbacks and all seven retained original PR archive identities. All seven
were refused as `run_identity` before a download or attestation attempt because
they are PR executions outside this main-only contract. Receipt
`9dfdc4767b117cfeec1043f5fcdbe6e4488e219519597edfe4d119b38308fcbd`
binds the exact receiver, provider observations and original ZIP digests. This
checks that existing evidence is not relabelled; it neither authenticates those
PR artifacts nor evaluates an operational admission threshold.
