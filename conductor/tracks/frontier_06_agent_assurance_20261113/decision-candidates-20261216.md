# Requested decision model trials — 16 December 2026

The owner requested Mammoth 27B, Elephant 9B and Nemotron 3.5 Decision 8B
for the existing comparison pipeline. This increment extends F06's existing
catalogue producer and metadata review queue. It does not create a new provider,
change the Liquid hosted transport, or change the canonical role-admission registry.

## Current execution policy: free public runners only

The owner's 16 December instruction restricts these three requested trials to
free public runners with a total spending ceiling of USD 0. The paid A100
proposal is cancelled. The shared
[execution policy](https://github.com/edithatogo/models_lang/blob/main/docs/free-public-decision-runners.md)
and `runner_policy` in its trial catalogue govern eligible routes: standard
GitHub-hosted runners in public repositories for offline checks, and anonymous
public ZeroGPU only within its actual available free quota. Exhausted quota
keeps execution held; it does not authorize a paid fallback, upgrade or credential use.

The existing catalogue, request export, preflight, saved-response evaluator and
contract tests remain available on standard public runners. Their
[published hardware](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)
provides no CUDA GPU and is insufficient for the exact BF16 serving runtimes.
[Larger and GPU runners are billed even for public repositories](https://docs.github.com/en/billing/concepts/product-billing/github-actions)
and are excluded. Do not substitute a chargeable hosted alias or a different
quantized checkpoint for a requested pinned model.

Eligibility under the free-runner policy does not establish loaded checkpoint
identity, native runtime qualification, independent calibration or admission.
Existing holds remain open until their own evidence is complete. This restriction
changes no frozen protocol, fixture, model or shared source pin, runtime allowlist,
workflow protection or held integration-model job.

## Source identities

| Candidate | Official checkpoint | Observed revision |
| --- | --- | --- |
| Base Labs Mammoth 27B | `baselabs/mammoth-1` | `858aab610d4d124315ebf72d2f36c5e7341f758f` |
| Base Labs Elephant 9B | `baselabs/elephant-1` | `2e80345f1e41b2c1eaff8ae2538c0ac657210c44` |
| NVIDIA Nemotron 3.5 Decision 8B | `nvidia/NVIDIA-Nemotron-3.5-Decision-8B-BF16` | `23d5cfcfa6df559b92b1d4be81c7d980055f829e` |

Publisher sources:

- [Mammoth model card](https://huggingface.co/baselabs/mammoth-1/blob/858aab610d4d124315ebf72d2f36c5e7341f758f/README.md)
  and [Elephant model card](https://huggingface.co/baselabs/elephant-1/blob/2e80345f1e41b2c1eaff8ae2538c0ac657210c44/README.md).
  Both require the MIT modifications and Apache-2.0 base conditions. Their
  publisher runtime uses OneJev with the model-specific patch and CUDA;
  the trained input limit is 16,384 tokens. Neither card establishes a CPU,
  GGUF or MLX decision-readout implementation.
- [Nemotron BF16 model card](https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Decision-8B-BF16/blob/23d5cfcfa6df559b92b1d4be81c7d980055f829e/README.md).
  The governing checkpoint licence is OpenMDW-1.1. Record the decision
  attention layout, precision and runtime separately; NVFP4 is a different
  checkpoint, not a substitute for the requested BF16 reference.

All three are native decision models. Compare complete option distributions
through their qualified `/v1/systemone` route, not generated chat text.
Provider confidence is not a verified probability of correctness on maintenance
tasks. Keep the existing frozen cohort, independent labels and paired evaluator;
record calibration, abstention/coverage, harmful decisions, latency and resources
when runtime evidence becomes available.

## Pipeline wiring and retained boundaries

`scripts/model_catalogue_watch.py` contains the three pinned `decision` seeds.
The existing surveillance workflow observes their exact public metadata and
reports source drift; it never silently updates their accepted revisions.
`scripts/model_review_queue.py` now retains every explicitly declared comparator
and unavailable comparator. The previous three-item slice hid all three new
entries after the existing Liquid, Bison and Joey candidates. This remains a
bounded configured list, not an unbounded search result or quality ranking.

The producer source/test blob pins in `scripts/model_catalogue_evidence.py`
are updated together so the receiving readiness job can verify the changed
catalogue. Inference, evaluation, promotion and write authority remain false.
All three exceed the initial eight-billion-parameter CPU screening budget;
actual device/runtime, complete asset, licence and task qualification remain open.

The [models_lang qualification programme](https://github.com/edithatogo/models_lang/blob/main/conductor/tracks/local-model-qualification_20261108/index.md)
owns shared runtime evidence. Do not treat the Base Labs hosted `latest` aliases
as proof of these local checkpoint revisions, or add them to the separate
free-provider or Liquid-only allowlists.

## Validation and rollback

Focused regressions exercise source identity, revision drift, existing resource
and licence holds, complete queue membership and explicit missing observations.
The new queue regression first failed because the three-item slice discarded
Mammoth, Elephant and Nemotron. The corrected catalogue, queue and evidence tests
passed locally: 54 tests on Python 3.15.2 at base
`9551fb291a8b335848addee3ab5cdcd45b57e4a2`.

The workspace disconnected before the required full policy suite could run.
The reconstructed watcher and watcher-test contents match the tested Git blobs
`14e9922a008ca5549ead8e0b63118028199e0348` and
`c7455f7825f286deb70ad6efd5acddf4240efd06`. Exact-head full CI and
independent review remain receiving requirements; the 54 focused passes do not
establish them. No model weights were downloaded and no inference or paid endpoint
was invoked.

Rollback consists of reverting this coherent catalogue/queue increment and its
matching producer pins. Historical trials and existing role gates are unaffected.

## Offline native maintenance adapter — 16 December 2026

The next F06/#192 increment makes these candidates usable with the existing
maintenance experiment through `scripts/decision_candidate_trial.py`.
It reuses the frozen 16-case fixture and both normal/reversed option orders from
`decision_native_batch`, with the existing split-level probability, Brier,
threshold and order-sensitivity evaluators. Each candidate has 32 ordered
requests. The two arms are option orders of the same candidate, not a new
incumbent comparison or independent reference set.

The protocol is `tests/fixtures/native-maintenance-trial-v1.protocol.json`,
SHA-256 `dfee0266956019b0efa643b092aa361c6f7221f0eb68f509fda08d6d7c4e08e3`.
It freezes the existing question, criteria orders, fixture identity and declared
denominator. Candidate/checkpoint identities come from the three existing
catalogue seeds. The shared package owns native choice/noul/score parsing
and transport. The original accepted pin was
`ae72bcc2c39e2ea91319af5b11e29d69547ec987`; the 28 December issue-profile
follow-through accepts received package 0.2.0 at
`195c374eb6cdc585dcfae538a4bd41f3bc308fe8`
([producer PR #54](https://github.com/edithatogo/models_lang/pull/54)).
This maintenance consumer retains its version-1 bundle and expectation default;
the new explicit profiles do not change its question or frozen protocol.
This consumer's frozen question is a binary native choice;
it does not reinterpret another primitive as eligibility.

Saved evaluation rebuilds the expected bundle, verifies its actual file hash
and validates the complete ordered run ledger through that shared contract.
Every error remains recorded and counted as invalid evidence in the existing
probability diagnostic; it cannot enter a successful-response denominator.
The frozen eligible denominators remain eight cases per split and order.
The evaluator retains probability vectors, separate provider confidence and
reported usage counters. Native output counters need not be zero and are not
interpreted as generated prose. The PPM projection retains the existing
round-half-even evaluation convention; no probability renormalization occurs.

This path never calls transport or loads a model. It reports zero new requests,
preserves the saved source execution mode separately and cannot score preflight
as model measurements. A saved response does not attest loaded weights:
`executed_checkpoint_revision` stays null. Existing Liquid-only APIs, CPU probe,
hosted accounting, catalogue holds and role-admission policy remain separate.
No independent labels, calibrated correctness, admission, promotion or writer
authority follows from software validation or synthetic response fixtures.

### Use with saved evidence

Install the source-pinned shared contract using the README development command.
The policy CI lane installs the same reviewed source without resolving additional
dependencies, then runs these tests within its existing full suite.
The isolated preflight explicitly permits this source-pinned first-party package;
its import guard still rejects unapproved dependencies. The held integration-model
job keeps its original three-module validation and unconditional model hold;
only the full policy suite needs the native-contract source preparation.

```sh
.venv/bin/python scripts/decision_candidate_trial.py \
  --export-model baselabs/elephant-1 --output /tmp/elephant-maintenance.bundle.json
.venv/bin/python -m models_lang_decisions.runner \
  --bundle /tmp/elephant-maintenance.bundle.json \
  --output /tmp/elephant-maintenance.preflight.json
```

Repeat export with the Mammoth or Nemotron checkpoint ID for its own bundle.
The shared recorder owns saved-response replay and separately admitted execution.
After it has produced a complete response ledger for these exact bundle bytes:

```sh
.venv/bin/python scripts/decision_candidate_trial.py \
  --bundle /tmp/elephant-maintenance.bundle.json \
  --evaluate-run /tmp/elephant-maintenance.run.json \
  --output /tmp/elephant-maintenance.evaluation.json
```

Output paths must be new; frozen bundles and reports are never overwritten.
The initial missing-adapter regression failed before implementation, then all
eight new adapter tests and 13 existing native boundary tests passed on Python
3.15.2. A transitive import-guard regression failed before that dependency was
declared, then all 23 preflight tests passed. The first full unittest run executed
3,085 tests with 69 skips: 31 failure subcases exposed the held-workflow setup
comparison, which was corrected without changing that workflow; its 11 focused
tests then passed. Two failures and one error came from this executor denying
Unix-domain socket creation (`EPERM`) in the existing offline-DLP socket tests.
Those tests and their requirements were retained. Conductor installation/context
and diff checks passed. After the fixes, the canonical full policy runner
executed 3,087 tests in 251 modules: 250 modules passed, with only those same two
socket failures and one socket error remaining; there were 69 skips, zero crashes
and zero timeouts. Changed-only preflight passed all five checks, including all
three changed test modules under the isolated import guard. Exact-head hosted
acceptance remains required for this increment. No inference, weight download,
paid request or credential access was used for these tests.
