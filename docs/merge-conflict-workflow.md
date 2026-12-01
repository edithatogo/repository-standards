# Merge conflict workflow

The integration lane belongs to F03/F06 and [issue #192](https://github.com/edithatogo/repository-standards/issues/192).
The live inventory reports what needs attention. The offline candidate tool
constructs proposals from exact Git objects. Independent verification and native
repository protection remain the authority for accepting a change.

## Available commands and automation

| Component | Behaviour | Evidence boundary |
| --- | --- | --- |
| `pr-integration-plan.yml` | Scans up to 100 open PRs every six hours, on every `main` update, or by manual dispatch; publishes a fixed-text job summary and the existing signed JSON archive. | Metadata triage; no PR code checkout, retries, repairs or remote writes. |
| `scripts/merge_conflict_candidate.py` | Previews exact head/base commits in an isolated bare object store; proposes bounded JSON repairs when native Git has content conflicts. | Local proposal artifact; all conflict paths must be allowed and independently verified. |
| `scripts/merge_conflict_models.py` | Plans role-specific local model candidates using immutable revisions, explicit resources and evidence bindings. | No download, inference or model promotion. |
| `merge-conflict-qualification.yml` | Exercises real Git conflicts, deterministic repair, independent oracles, local compare-and-swap and compensating rollback on invented inputs. | A synthetic local receipt; not a GitHub App/protection/remote-rollback canary. |
| `local-integration-model-benchmark.yml` | Runs validation-only checks while the experimental inference job remains under a literal unconditional hold. | Historical NLI results do not admit a repair model or authorize new inference. |

The model timeout contract requires GNU coreutils. The held invocation and native
tests verify the provider; on systems offering both implementations they select
`gnutimeout`. The production model runner remains `ubuntu-24.04`. A provider with
different process-group termination behaviour cannot satisfy this contract merely
by accepting the same command-line flags.

The canonical inventory JSON stays at schema version 1. Its file inventory,
attestation identity and disposition vocabulary are preserved for F07 consumers.
The verifier's exact component pins must move with any changed scanner bytes.
Older receipts retain their original revision-bound evidence; do not relabel them
as execution of the new scanner.

The inventory command has a 90-second deadline and a five-second forced shutdown
interval. Its capture is limited to four MiB plus one overflow byte; pipe failures
and parser overflow prevent a successful signed plan. Parsing rejects duplicate keys, non-finite values, malformed UTF-8,
oversized input and incomplete/contradictory green check records. The summary
contains validated PR numbers and fixed instructions, never PR titles, bodies,
labels, log text or model output.

All updates to the target branch can create conflicts, so the `main` push trigger
is not limited to scanner changes. The scheduled sweep covers other transitions.
Do not assume instant detection of every PR event. GitHub documents that ordinary
`pull_request` workflows do not run for conflicting PRs and that the default
public-repository `pull_request_target` policy begins enforcement for affected
repositories on 2 December 2026. This implementation does not require changing
that policy. Sources: [event behaviour](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#pull_request)
and [target-event policy](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target).

## Offline candidate preparation

Use the qualified Python 3.15.2 environment from the root README. The caller must
provision an isolated bare object store containing the exact ancestor, PR head
and target commits. Acquisition is a separate, trusted step. Never execute the
PR's build scripts or Git hooks while acquiring or inspecting objects.

```sh
.venv/bin/python scripts/merge_conflict_candidate.py \
  --repo /path/to/isolated/objects.git \
  --head FULL_PR_HEAD_SHA \
  --base FULL_TARGET_HEAD_SHA \
  --allow-path src/options.json \
  --output /path/outside-the-object-store/candidate.json
```

The tool uses native three-way Git first. A clean Git merge is a candidate tree,
not proof of semantic correctness. For content conflicts it requires one common
ancestor and an explicit allowlist covering every conflict. Renames, ambiguous
merge bases, special file modes and undeclared conflict paths are held.
Before merging, bounded Git commands inspect the head, base and ancestor for
attributes, tree size and blob sizes. The same limits cover clean result trees.
A repair receipt names Git's unresolved tree as `conflicted_tree_sha`; it contains
replacement file envelopes and no assembled repaired tree.

The JSON fallback merges independent object-key changes, including nested keys.
It treats arrays atomically, preserves exact numeric tokens and rejects duplicate
keys. Conflicting values and delete/modify ambiguities are held. Even independent
keys can interact, so the resulting document must pass separate behaviour and
contract checks. It never applies blanket `ours`, `theirs` or union resolution.

Proposal envelopes bind each input and output to its SHA-256. Paths, sizes,
nesting and file modes are bounded. CI, security, tests, evidence, policy,
dependency manifests/locks and scientific contracts are protected from this
generic repair path. An allowlist cannot override those protections. A developer
can still make an ordinary reviewed change through the owning lane.

## Model roles and selection

The [model policy](../profiles/merge-conflict-models.json) and
[model comparison guide](merge-conflict-models.md) contain the exact candidates,
revisions, declared licences, artifact metadata and intended resource tiers.

1. Native Git, structured merge rules and lexical/symbol retrieval run first.
2. Embeddings and a reranker are optional context-selection challengers when the
   lexical baseline fails. They do not decide whether a repair is correct.
3. A compact code model proposes a minimal replacement using ancestor/head/base
   context. A stronger local model is an explicit resource-qualified escalation.
4. NLI can flag lost textual requirements. It cannot establish program equivalence,
   passing tests, security or merge eligibility.
5. Independent tests, parsers/type checks, contract oracles and existing scanners
   assess the candidate. A model cannot supply its own acceptance receipt, change
   a test to make it pass, run a shell command or obtain a repository write token.

Model selection must bind the actual quantized artifact, tokenizer/config,
runtime, rights review, context/output limits and measured memory/latency. A Hub
revision or provider-reported hash is not local byte verification. A memory
estimate is not measured peak memory. Mixture-of-experts active parameter counts
are not total weight memory.

Keep a frozen synthetic development cohort and a separate held-out cohort.
Evaluate branch-intent loss, harmful acceptance, abstention, successful independent
repairs, latency, peak memory and cost per durable repair. Compare each extra model
with the deterministic baseline before adding it to the execution path. The
existing F06 role-admission and paired-comparison contracts remain authoritative;
catalogue discovery cannot promote a model automatically.

## Validation and receipts

```sh
PYTHONPATH=scripts .venv/bin/python -m unittest discover -s tests -v
.venv/bin/python scripts/merge_conflict_canary.py \
  --revision "$(git rev-parse HEAD)" \
  --output /path/outside-the-checkout/merge-conflict-canary.json
```

The canary first proves that native Git reports an actual textual conflict. It
then proposes a repair and compares it with a separately specified, type-sensitive
oracle before touching disposable refs. Its negative controls cover discarding
the other branch and substituting JSON booleans/floats for intended integers.
It exercises stale head/base refusal, repeat-apply refusal and compensating
rollback without changing the synthetic target branch during application.
The CLI checks that the executed source and oracle bytes match the declared
revision; a dirty or substituted source cannot produce a passing receipt.
The receipt path must be a new file outside the checkout. It is created with
owner-only permissions; existing files and symbolic links are refused.

## Remaining operational acceptance

The remote writer uses the existing F03 control plane. Before enabling it, the
existing owners must supply and verify the following evidence:

- Complete authorized F01 inventory and F02 native protection allow/deny canaries.
- A scoped, short-lived GitHub App credential and an explicitly opted-in disposable
  repository; no credential values belong in chat, source or artifacts.
- Actual remote tests for stale base/head, permissions, protected paths, retries,
  idempotency, no overwrite, native required checks and compensating rollback.
- Independently qualified model/runtime/asset evidence before any model execution.
- An opt-in `standards_check` pilot, then registry-directed consumer acceptance.

The repository's mandatory human-approval count remains zero. Automated review,
required checks and observed operational evidence are still required. A source PR
or passing synthetic canary does not complete remote activation or estate rollout.
