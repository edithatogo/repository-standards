# Requested decision model trials — 16 December 2026

The owner requested Mammoth 27B, Elephant 9B and Nemotron 3.5 Decision 8B
for the existing comparison pipeline. This increment extends F06's existing
catalogue producer and metadata review queue. It does not create a new provider,
change the Liquid hosted transport, or change the canonical role-admission registry.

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
