# Native target and research qualification follow-up

Date: 15 December 2026. Coordination: [#458](https://github.com/edithatogo/repository-standards/issues/458).
This continues the received [capability package](reasoning-capabilities-20261215.md),
using the existing F06, rcagent DM02 and Iatonoesis T03/T14 owners. Archived
repositories remain excluded. No general inference engine or clinical use is
admitted by this package.

## Fresh-rebuild source attribution rejected

The separate [Lemmalog experiment](../../../experiments/lemmalog-recompute-conformance/README.md)
tests the proposed complete-snapshot workaround at the already inspected revision
`9cc2cf1bc050ddd67cc1c6b644953377b0b9ef9d`, with default features disabled and
confidence fixed at one. A fresh engine receives all edges before evaluation;
the test then repeats complete invalidation and evaluation. An independent
standard-library graph oracle supplies positive-length reachability and the union
of all contributing edge-source identities.

Observed result: **four tests, two passed and two failed, exit 101**. Reachable
pair sets matched the oracle, but two recursive source unions were incomplete.
An acyclic five-edge graph already provides a decisive counterexample: a short
`a-d-e` route and a longer `a-z-y-d-e` route should both contribute to the
downstream `a-e` receipt. Only the two short-route sources were reported.
Relabeling the same topology changed completeness. Repeating full invalidation
did not repair the omissions; the separate cyclic fixture also failed.

The inspected profile is rejected as complete recursive source-attribution
authority. Building a broader ledger or benchmarking this rejected profile would
not resolve that necessary correctness failure. Retain the existing domain
provenance implementations. A changed upstream revision must pass both frozen
experiments before wider semantic qualification. This is not a universal rejection
of Boolean or nonrecursive uses or a claim that upstream promises this application's
source-union contract.

The [receipt](../../../experiments/lemmalog-recompute-conformance/receipt.json)
binds eight source/output files, Rust 1.100.1, the feature closure and the unaltered
failure output. Formatting and Clippy passed. Independent read-only review checked
the oracle, pinned evaluator mechanism, all new hashes and all ten original
experiment hashes. The original `experiments/lemmalog-conformance` tree remains
`884d8155570018a17bbb2e38dc2927dfafbf6403`. Neither failed experiment is an ordinary
policy CI gate; passing policy CI does not turn its failures into success.

## rcagent native target qualification

The existing native workflow is extended to actual hosted Linux, macOS and Windows
executables. The same production subprocess adapter must check all 256 disposition
cases, 256 explanation cases and 12 independently authored reason cases on each
host. The receipt adds observed operating system and machine; each artifact also
contains the actual compiler identity and existing binary/provider/oracle digests.
No new harness, provider, protocol or default runtime is introduced.

Local Linux Rust 1.100.1 formatting, Clippy, three native tests, locked build and
the complete native caller parity passed. The frozen oracle remains
`171f198b334bdf54f510e9131362620503669c67e0b0e5694cd211751b38d8e0`; provider
`0de3d897364a89a327e19085e9a33e0cc588f3ec` remains fixed. Independent review found
no blocking issue in the five-file change and confirmed the unchanged frozen
oracle, production adapter, Rust crate source, dependency pins and offline-security
workflow.

The strict local suite retained 6,479 passes, 11 skips and 53 failures. One history
fixture passed after its exact Git object was fetched; 52 unchanged socket tests
are blocked by this workspace's AF_UNIX EPERM. No test was weakened. Submitted
and receiving hosted results are recorded separately below. Native receipts
qualify only their observed targets and bounded synthetic contract; installation,
owner devices, model/data admission and clinical qualification remain separate.

The first [three-host run](https://github.com/edithatogo/rcagent/actions/runs/49442185138)
passed Linux and macOS but failed Windows before compilation: Cargo's recursive
checkout of the unchanged pinned provider exceeded a Windows path-length limit
inside a documentation-tooling submodule. No Windows parity result exists for that
attempt. Preserve that failure while correcting runner checkout configuration;
repeat the real native checks with the same provider, lock and assertions.
The corrected head is `4863a9c64277747128e4376f29bc39be65d510ed`, tree
`53df2b44c4e5ab3a3206be4e003184ad322ca959`. It sets Windows Git long-path support
and a short `CARGO_HOME` in the existing workflow; no provider or lock change.
The corrected [submitted native run](https://github.com/edithatogo/rcagent/actions/runs/49443056131)
passed all three actual hosted targets: Linux x86_64, macOS arm64 and Windows x86_64.
Each passed both 256-case protocols and the 12 independent reason fixtures.
Ordinary submitted checks and the receiving runs remain separate prerequisites.

The first corrected-head Quality attempt retained one macOS failure in
`test_ignored_term_fails_and_is_sent_once`: KILL was sent, but the child was not
reaped under the test's `cleanup_grace=0.1` bounded stop procedure. It reported 6,523 passes,
19 skips and one failure, with 94.72% coverage. The exact process implementation,
stop tests, dependency lock, project manifest and Quality workflow blobs match
received `4208e77`, whose macOS run passed this file. The code preserves a bounded
reap timeout; a scheduling delay is a supported possibility, not a proven cause.
One targeted failed-job retry was requested without changing assertions or deadlines.
The [retry](https://github.com/edithatogo/rcagent/actions/runs/49443056118/job/152205077179)
passed all 28 process-stop tests and reported 6,524 passes, 19 skips and 94.72%
coverage. The [combined gate](https://github.com/edithatogo/rcagent/actions/runs/49443056118/job/152207844477)
required all four matrix inputs, combined four coverage files and passed; its
displayed total is 95% coverage. The final Ubuntu aggregate gate and all ordinary
submitted workflows passed. The original failed attempt remains retained.

[PR #276](https://github.com/edithatogo/rcagent/pull/276) merged normally at
`36a0a47c6e89b30abd884eb75d412acc0d6ae0b0`, with the reviewed tree
`53df2b44c4e5ab3a3206be4e003184ad322ca959`. The actual receiving
[native push run](https://github.com/edithatogo/rcagent/actions/runs/49446794339)
passed all three hosts and every parity assertion. Its three original ZIPs and
the five earlier successful target archives are retained with byte/member hashes
in the [native evidence receipt](evidence/native-targets-20261215/receipt.json).
The receiving Windows binary hash differs from the submitted build and is
recorded independently; parity success is not a bit-reproducible-build claim.
The six receiving compiler/parity members passed the actual pinned privacy
guard without findings, advisories or text coverage gaps. All eight ordinary
receiving push workflows passed, including [Quality](https://github.com/edithatogo/rcagent/actions/runs/49446794182)
and [Agent Skill Conformance](https://github.com/edithatogo/rcagent/actions/runs/49446794243).
Quality accepted all four matrix inputs and passed the combined 90% floor,
reporting 95% displayed coverage. Linux Python 3.11 and 3.15.2 each passed
6,543 tests; macOS passed 6,524 with 19 skips, and Windows passed 6,208 with
335 reported skips. The independent release mutation gate killed
all 24 mutants with zero excluded verdicts. The existing offline job remains
queued and is not included among those eight passed workflows.

## Existing Iatonoesis experiment repaired

The previous MONDO temporal replay's candidate pool contained only 162 of 475
future assertions, and none of its six calibration arms qualified. The existing
[PR #67](https://github.com/edithatogo/Iatonoesis/pull/67) already implements the
larger historical MONDO/HPO lexical-semantic-graph factorial at caps 16/32/64,
with unchanged controls, pretrained embeddings and a graph neural comparator.
It is reused instead of adding another experiment or a differentiable dependency.

The actual acquisition blocker was a 61-character June 2026 HPO digest. The
[publisher asset metadata](https://api.github.com/repos/obophenotype/human-phenotype-ontology/releases/assets/455569162)
independently supplies the complete SHA-256 and 11,222,341-byte size. The repair
restores the missing characters and validates all declared byte/hash pins before
model loading or acquisition. All six other pins and the existing scientific
design remain unchanged. All three HPO assets passed actual existing byte/hash
and release-header verification; no model fitting or ranking was part of that check.

Eight new acceptance cases failed before implementation, then passed. The pinned
Python 3.13.5 CPU regression passed 25 ontology/MONDO tests without skips and
94.76% combined coverage; the repository suite passed 787 tests with six optional
skips under Python 3.15.2. Independent review verified the publisher/model
metadata, early rejection boundaries, unchanged functions/protocol/results and
retained coverage artifacts. Original local test totals are recorded from the
writer's command output, not represented as separately archived raw logs.

The corrected source and unchanged configuration were frozen before the existing
same-repository PR workflow executed. The [actual replay](https://github.com/edithatogo/Iatonoesis/actions/runs/49441489777)
succeeded, including real SapBERT inference and all unchanged source/model checks.
Its actual checkout, environment, source/model identities, comparisons and prior
failed execution are retained in the [executed receipt](https://github.com/edithatogo/Iatonoesis/blob/9053f965bae0f928dea59c2ad1a1770b3554461d/research/results/T03-ontology-factorial-transfer-v0.1.1.md)
and byte-identical archives. The successful ZIP has SHA-256
`3a3f42ec5eeb19a8e15f3e2ec0c7e78fcca5a9835cfe5178d6a53b91dba36b65`;
the prior failed ZIP retains
`28fb0321bb157a9ff8533b93c1bc0a5101c959c4b59bc56f8c77f3095ffb0e96`.

| Test population | Queries | Eligible assertions | Fixed LSG:32 pool | LSG:64 pool |
|---|---:|---:|---:|---:|
| MONDO | 42 changed + 42 unchanged | 47 | 16/47 (34.04%) | 24/47 (51.06%) |
| HPO | 29 changed + 29 unchanged | 29 | 22/29 (75.86%) | 26/29 (89.66%) |

The 31 MONDO and seven HPO misses in LSG:32 remain in downstream recall
denominators. Adding channels at a fixed budget did not uniformly help: MONDO
graph-only at cap 32 recovered 19/47, while HPO semantic-plus-graph recovered
24/29. All 14 ontology/arm fallback records retain null thresholds and zero
activations; none selected a fit threshold, and no confirmation-stage Wilson
bound is invented. The GNN exceeded its zero-message ablation but did not exceed
semantic or MLP MRR on either ontology. Its HPO MRR was below the rule baseline.

This remains a retrospective ontology-curation benchmark with dependent sources,
sampled unchanged controls and aggregate-only retention. Its MRR denominator
includes unchanged queries and is not directly comparable to the earlier
changed-only MONDO replay. The evidence does not select a production policy,
justify another reasoning engine, admit a model or close T03/T14. The source,
tests, workflow, original protocol and original results are unchanged in the
additive evidence commit `9053f965bae0f928dea59c2ad1a1770b3554461d`, tree
`ccfc5e22a7b6c02520325cd6391f7a02a392b730`.

Its automatic [final PR replay](https://github.com/edithatogo/Iatonoesis/actions/runs/49445775566)
also passed, at actual checkout `447024f041770b8122c4515d89762fadb426d985`.
All seven frozen scientific files remained identical. The entire result payload
matched the first execution after excluding exactly five elapsed-time values:
all 120 pool hashes, 14 prediction hashes, five trained-model hashes, source/model
identities, ranking metrics and calibration outcomes matched. There were zero
non-timing numeric differences. The environment packages and 379/379 covered-line
totals also matched; this is line coverage, not a branch-coverage claim. Repeating
the same fixed benchmark does not supply independent scientific validation.
The exact received second archive and complete member comparison are retained
in the [replay qualification receipt](evidence/ontology-replay-20261215/receipt.json).
The original successful and failed archives remain in Iatonoesis; this additive
central receipt avoids a further evidence-only source commit triggering another
unchanged scientific replay.

[PR #146](https://github.com/edithatogo/Iatonoesis/pull/146) merged normally at
`e7bf69ad4126e5776379bba4f449d55302c7571c` with the complete reviewed tree
`ccfc5e22a7b6c02520325cd6391f7a02a392b730`. Its receiving
[CI](https://github.com/edithatogo/Iatonoesis/actions/runs/49447597756),
[privacy](https://github.com/edithatogo/Iatonoesis/actions/runs/49447597480),
[community](https://github.com/edithatogo/Iatonoesis/actions/runs/49447597590) and
[Scorecard](https://github.com/edithatogo/Iatonoesis/actions/runs/49447597463)
workflows all passed. The scientific workflow has no push trigger: the observed
scientific executions are the two explicit PR checkouts above, not an invented
replay on the receiving commit. Receiving source-tree equality preserves their
source identity.

The actual staged and full-history/current-text privacy gates passed with their
binary coverage gaps and numeric advisories explicit. Complete archive-member
review separately retains a nonpassing supplemental scan on two model metadata
digests. Both were reproduced from the author's immutable companion-file bytes;
the derived summary labels its file digests as SHA-256 content identifiers.
The original ZIPs, nonpassing scan and narrow manual disposition are preserved.
No scanner admission, registry change or waived repository gate is involved.

## Existing offline scanner prerequisite

The [existing rcagent receiving job](https://github.com/edithatogo/rcagent/actions/runs/49405396524)
was still queued on observation, with job `152066093686`, `runner_id=0` and labels
`self-hosted`, `linux`, `x64`, `ai-security-offline`. This proves no runner had been
assigned to that job; authenticated runner inventory was not available and is not
inferred. Its reusable workflow requires a preconfigured digest-selected image
and network-disabled Docker execution. `enforce_ai=false` does not remove those
runtime requirements. The ordinary branch ruleset did not require this job.

No labels, scanner requirements, verified-image rules, hosted-inference settings
or merge protections are changed. Provisioning and qualifying that existing
offline environment remains a distinct operational prerequisite; a queued job is
not counted as passed.

After #276 received, the [new receiving run](https://github.com/edithatogo/rcagent/actions/runs/49446794848)
remained queued with job `152209920957`, `runner_id=0` and the same four
labels. All eight ordinary receiving workflows passed separately. The existing
runner/image prerequisite remains open; no further retry or runtime alteration
was used to manufacture a scanner result.

## Central review and delivery

Independent read-only reviews covered the native target change, Iatonoesis repair,
fresh-rebuild experiment and central selection records. The required local
Python 3.15.2 policy suite ran 2,382 tests in 102.000 seconds: 2,318 passed, 61
capability skips, two failures and one error. All three failures are the unchanged
offline DLP AF_UNIX tests denied by this workspace. They remain visible; actual
hosted qualification is required for the submitted source.

The first [rcagent change #276](https://github.com/edithatogo/rcagent/pull/276)
froze head `e698b127c588be431f62caaae0cdff33858cb95e`, tree
`03e88fceebe413660ef0020db59ac7fad7a557f3`. Its preserved Windows failure led
to the corrected, qualified head and normal receiving commit recorded above.
The [Iatonoesis repair #146](https://github.com/edithatogo/Iatonoesis/pull/146)
freezes head `cabcc3cd7516b70eaf0435e3d31b61a606ce4242`, tree
`b811f65fa5e12adda7d742b755bd9c070e93e516`, before its first corrected replay.
Its actual PR merge candidate `ed795f1dcb91a4d5cea24acd364982ed92fbdc31`
has that identical tree and the expected original-main/reviewed-head parents.

Pre-transfer scans used the actual unchanged consumer pins: rcagent `731a9726`,
Iatonoesis `b30b07bc` and central `61bb1a8d`. Their real-runtime canaries and full
reachable-history/current-text audits passed without blocking findings; existing
advisories and binary/submodule coverage gaps remain explicit. All outgoing text
was separately scanned. An initial rcagent audit mistakenly used the older
`57e4a2ef` provider and failed on already reviewed synthetic/template identities;
that diagnostic is not the consumer's configured gate. Reconciliation verified
all 22 existing exact fingerprints at the actual pin, without changing a registry,
scanner, fixture or workflow. Its configured full and five-file staged scans passed.

Both consumer changes were normally merged with the source and receiving
evidence recorded above. The central PR and its subsequent receiving commit
and actual checks are recorded on [#458](https://github.com/edithatogo/repository-standards/issues/458);
this source document does not predeclare its own future CI. The current
[adoption record](../../../profiles/neurosymbolic-adoption.json) preserves all
17 historical source reviews and every prior delivery while appending these
two received changes. The whole F06 programme and wider scientific, model,
clinical and owner-device acceptance remain open.

## Boundary and distribution continuation — #460

The user's subsequent 15 December instruction to complete remaining work is
tracked in [#460](https://github.com/edithatogo/repository-standards/issues/460).
The prior received commits and failures above remain historical evidence.
This continuation reuses the same consumer owners and independent references.

rcagent's prepared package adds pure Operation/request/result mappings, exactly
two canonical schema resources in its existing wheel, and a standard archive
of the tested native executable. It re-extracts the package and repeats the
existing 256/256/12 parity checker. No runtime registration, provider dispatch,
retry authority, new installer or default change is introduced. Independent
review found no blocking issue. The required local gate remains nonpassing:
6,507 passed, 11 skipped and 52 unchanged AF_UNIX failures, with 94.66% coverage;
all static/governance checks and seven benchmarks passed. Submitted and receiving
hosted package checks are still required for this new increment.

Iatonoesis [PR #147](https://github.com/edithatogo/Iatonoesis/pull/147) freezes
source `25744c71b744dbd0a59f2179fab096848a05a01c`, tree
`bbe95d1e3ffcaa1e1962e12c0d4ffd4029f31176`. One existing metrics helper validates
calibration evidence for the ontology and both SciFact gates; the existing NER
import receives it without another implementation. Unknown/nonboolean outcomes,
nonfinite scores and invalid public controls fail before selection. Both SciFact
runners reuse their previously executed immutable model pins through one shared
validator. All original scientific grids, formulas, splits, labels, inputs and
results remain unchanged. Independent review reverified the original SciFact
freeze and the necessary ontology support bound: the fixed calibration pools
contain at most 49/107 confirmable queries against at least 110 required across
two disjoint halves. This is a necessary bound, not a new calibration policy.

The full local research suite passed 914 tests with six optional skips and three
subtests; all 175 focused CPU tests passed. All 1,452 valid-input differential
checks matched the prior gate outputs. The prospective amendment and 13 exact
source/protocol/workflow hashes were recorded on #460 before opening the PR.
The three external replay workflows retain their existing inputs and model
identities. The unchanged synthetic temporal-information workflow also runs for
the shared metrics module; the amendment's three-workflow instruction describes
the external comparisons. New execution artifacts, comparisons and receiving
checks must be recorded separately before acceptance.

### Hosted rcagent scanner preparation

The historical unassigned self-hosted job above is not the only available route.
The [existing shared hosted route](../../../security/offline-ai/provision/DAPANE_HOSTED.md)
now has an explicit rcagent profile using the previously accepted image producer
`bd1f5ef0168cb303d0ebaa2f1aeedad05a94bf0d`. The actual source/model/image and
vulnerability controls, isolation and Dapane profile remain intact. rcagent
requires scanner-model verification and `enforce_ai=false`; no application
interception or release qualification is inferred.

Consumer-policy dependency `b5a12d0e53467b553d813e224a0b14ef080d9327`, tree
`8ea0c7ba02b3225e3d3a8a108e1d1b58773eddee`, is a direct child of the accepted
Dapane policy. Its sole change copies one already admitted exact rcagent template
fingerprint. All 161 prior reviews and the strict scanner source remain intact;
the 126,198-byte registry remains under the unchanged 128 KiB cap. Current-main
registry/scanner files are not replaced by the historical dependency lineage.
The real Gitleaks suite passed 57 tests with no skips. Its full local historical
suite passed 319 tests with 55 capability skips. Actual staged and full-history/
current-text privacy checks passed, retaining four previously reviewed nonsecrets
and nine existing public-metadata/numeric advisories in the full scan.

The shared workflow's 16 actual guard/receipt tests, 12 existing selector tests
and syntax checks for 19 Bash scripts passed. The required central local suite
ran 2,387 tests: 2,323 passed, 61 capability skips, two failures and one error.
All three unsuccessful cases are the unchanged AF_UNIX tests denied locally;
no gate was weakened. The complete central hosted policy/privacy/image checks,
then fresh actual rcagent PR and receiving scans, remain required. Publication
uses the existing source S followed by a pin-only child P, retaining the strict
source selector and preserving ancestry on reception. A published dependency
or passing source test alone does not qualify the consumer.
