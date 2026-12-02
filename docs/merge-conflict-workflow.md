# Merge conflict workflow

The integration lane belongs to F03/F06 and [issue #192](https://github.com/edithatogo/repository-standards/issues/192).
The live inventory reports what needs attention. The offline candidate tool
constructs proposals from exact Git objects. Independent verification and native
repository protection remain the authority for accepting a change.

The [scheduled and event-driven controller](merge-conflict-automation.md) adds
public-estate discovery, per-repository wakeups, bounded recursive preparation
and a durable public proposal queue. Its remote writer and model execution remain
separate qualification gates.

## Scope and central installation

One verified `repository-standards` checkout can provide the tooling for multiple
explicitly selected repositories. A single invocation can process up to four
targets from an explicit manifest, with separate repository objects, exact
commits, allowed conflict paths and private receipts. Consumer repositories do
not need separate copies of the policy code or its tooling dependencies.

| Surface | Current scope and adoption |
| --- | --- |
| GitHub automation | The signed integration scanner retains its single-repository contract. The separate conflict controller discovers public owned repositories every six hours; consumer callers observe their own repositories. Neither scans a local computer. |
| Central local tooling | A pinned local installer creates one private directory and a launcher for single-target and batch commands. Each target uses its own caller-provisioned isolated bare object store; the commands do not enroll repositories or modify working clones. |
| Consumer GitHub repositories | A small SHA-pinned caller is rendered by `merge_conflict_enroll.py` and adopted through scoped consumer PRs in conflict/open-PR/rest order. It is separate from the additive managed-file manifest; managed-remediation apply mode remains refused. |
| Local Git hooks | A hook is a separate per-clone integration. No merge-conflict hook installer is supplied. Preserve existing hooks and `core.hooksPath`; installing central tooling alone does not register a hook. |

### Recommended shared installation

Keep the trusted source checkout and qualified policy environment outside consumer
product environments. The [pinned installer](#pinned-local-installation) copies the
fixed offline tooling into one new private directory, records its exact source
revision and verifies it before dispatch. A new version uses a new directory;
installation never replaces an earlier version. Different qualified model runtimes may require separate
environments within the central installation; sharing tooling does not require
changing consumer dependencies or combining incompatible runtimes.

When model assets have independently passed admission, a shared cache can avoid
duplicating their immutable bytes. Key entries by exact revision and content
digest, verify them before use, and expose the admitted assets read-only to an
isolated run. Consumer content must not be able to replace cached weights,
tokenizers, configuration or runtime code. Keep repository source, prompts,
generated candidates and private receipts outside the shared asset cache.
The current model planner does not create this cache, download assets or enable
inference; model execution remains held.

### Pinned local installation

Use a trusted `repository-standards` checkout, the qualified CPython 3.15.2
interpreter and an explicitly selected native Git executable. Git 2.38.0 or newer
is required for the existing
[`merge-tree --write-tree` interface](https://git-scm.com/docs/git-merge-tree/2.38.0).
This version floor is a compatibility check; qualification is evidence for the
actual tested runtime, not every OS or Git release meeting the floor.

The destination's parent must already exist, belong to the invoking user and
prohibit group/other writes. All source and installation directory components
must be real directories. The destination must be new and outside the source
checkout. Replace the example paths and revision with the explicitly selected
values; these commands do not search a computer for repositories.

```sh
STANDARDS_SOURCE=/absolute/path/to/trusted/repository-standards
STANDARDS_PYTHON=/absolute/path/to/qualified/python3.15
STANDARDS_GIT=/absolute/path/to/git
STANDARDS_REVISION=FULL_VERIFIED_TOOLING_COMMIT_SHA
STANDARDS_INSTALL=/private/standards-tools/version-001

"$STANDARDS_PYTHON" -I -S -B \
  "$STANDARDS_SOURCE/scripts/merge_conflict_install.py" \
  --source-root "$STANDARDS_SOURCE" \
  --revision "$STANDARDS_REVISION" \
  --destination "$STANDARDS_INSTALL" \
  --git "$STANDARDS_GIT"
```

The installer compares seven fixed source files with their Git blobs at the
selected full commit. The source checkout may contain unrelated changes; the
selected implementation and bootstrap bytes must match. Six files are copied
under `scripts/`: the existing batch, candidate, repair and baseline modules,
the existing bounded-process helper, and the launcher. No package installation
or additional Python dependency is needed for this standard-library-only path.

The installation contains those six files and `installation.json`. Directories
are owner-only (`0700`), files are owner-readable (`0400`), and no bytecode cache
is created. The manifest records the source revision/tree, fixed file inventory,
byte counts, Git blob identities, SHA-256 values, and observed Python/Git
executable identities. Native executables and their containing directories must
prohibit group/other writes. Runtime executables are selected trusted host tools;
their hashes do not qualify their shared libraries, the Python standard library
or the operating system.

Retain the installer result's `manifest_sha256` separately. The launcher requires
that exact digest on every invocation; it never computes a replacement expected
digest from the installation being checked. For example, from any working directory:

```sh
STANDARDS_INSTALL_SHA256=MANIFEST_SHA256_FROM_THE_INSTALLER_RESULT
"$STANDARDS_PYTHON" -I -S -B \
  "$STANDARDS_INSTALL/scripts/merge_conflict_launch.py" \
  --installation-sha256 "$STANDARDS_INSTALL_SHA256" batch \
  --manifest /private/merge-inputs/targets.json \
  --output-dir /private/merge-runs/run-001
```

Use the `candidate` subcommand with the existing `--repo`, `--head`, `--base`,
`--allow-path` and `--output` arguments for one store. The same private output,
bare-store isolation, path allowlist and independent-verification requirements
below apply. The launcher emits a small source-free outcome; complete proposals
remain in the requested private output files. A successful candidate returns
zero; a hold, incomplete batch or refusal returns two.

The launcher requires `-I -S -B`, checks the manifest and exact bounded inventory,
rechecks Python/Git executable identities, and executes the verified module bytes
without adding the installation or current directory to Python's import path.
It clears the environment before dispatch and restricts native command lookup to
the recorded Git directory. Changes to files, runtime identities, permissions or
the expected digest are refused. Unexpected files, links and duplicate or unknown
manifest fields are refused. The caller must keep the installation exclusively
owned and unchanged throughout each invocation.

The manifest is limited to 16 KiB, each source/payload file to 128 KiB, the fixed
source or payload closure to 512 KiB, and each executable identity read to 64 MiB.
Native version probes have a five-second/256-byte limit; local Git source reads
have ten-second deadlines and fixed output bounds. Existing candidate and batch
budgets are unchanged. These are bounded local operations, not a new service or
hard whole-batch deadline.

A failed installation removes only its own identified files/directories. If
cleanup cannot establish ownership or finish, `installation_cleanup_failed`
reports that retained data may remain; it never recursively deletes a substituted
destination. Existing installations and neighbouring files are preserved.

The source checkout, interpreter, initially executing installer/launcher and
operating system are explicit trust inputs. Matching local digests do not
authenticate a publisher or defeat an attacker controlling that bootstrap.
Installation and execution receipts retain `evidence_authenticated=false` and all
six authority fields false. No global PATH setting, Git hook, repository
registration, remote acquisition, model cache or write permission is installed.

### Explicit repository adoption

A coordinator using the central installation must receive an explicit repository
allowlist. Each entry must bind the repository identity and absolute local path,
allowed operations and conflict paths, verification requirements and resource
budget. Repository registration, permission to read local objects, permission to
prepare a proposal and permission to write a branch are distinct. An entry or a
successful candidate does not grant a GitHub token or override native protection.

Use separate candidate object stores and scratch output, with isolated verification
processes for each repository and run. Preserve the consumer's working tree, local changes,
agent instructions and stronger checks. Apply any accepted change only through
the owning repository's qualified transaction and protection path; the existing
candidate command produces an artifact rather than applying it to that repository.

The [batch command](#central-batch-preparation) implements explicit local proposal
orchestration. Its operation and resource limits are fixed by the reviewed tool;
it does not schedule itself, discover a workstation, enroll repositories or
install hooks. The GitHub rollout sequence remains a disposable write canary,
an opt-in `standards_check` pilot, then
registry-directed consumer acceptance under the
[remaining operational requirements](#remaining-operational-acceptance).

## Available commands and automation

| Component | Behaviour | Evidence boundary |
| --- | --- | --- |
| `pr-integration-plan.yml` | Scans up to 100 open PRs every six hours, on every `main` update, or by manual dispatch; publishes a fixed-text job summary and the existing signed JSON archive. | Metadata triage; no PR code checkout, retries, repairs or remote writes. |
| `scripts/merge_conflict_candidate.py` | Previews exact head/base commits in an isolated bare object store; proposes bounded JSON repairs when native Git has content conflicts. | Local proposal artifact; all conflict paths must be allowed and independently verified. |
| `scripts/merge_conflict_batch.py` | Runs the candidate command sequentially for up to four explicitly declared isolated stores and records every target outcome. | Local private proposals; any hold, error or unprocessed target makes the aggregate incomplete. |
| `scripts/merge_conflict_install.py` and `merge_conflict_launch.py` | Install a fixed local source closure in a new private directory, then verify and dispatch the existing candidate/batch commands. | Source and executable byte identity only; no authenticated provenance, enrollment, hook or remote authority. |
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
The supplied directory must itself be the bare Git root. A `commondir` redirect,
a `.git` redirect or Git discovery of a parent repository is refused. Native
commands explicitly pin the Git directory and verify that Git's actual directory
and common directory both equal the declared store before inspecting commits.

```sh
STANDARDS_ROOT=/absolute/path/to/verified/repository-standards
"$STANDARDS_ROOT/.venv/bin/python" \
  "$STANDARDS_ROOT/scripts/merge_conflict_candidate.py" \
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

## Central batch preparation

Keep one verified checkout and policy environment. Provision the exact Git
objects separately into exclusively owned bare stores, then write a private
manifest. Replace the illustrative commit strings below with the actual full
40-character head/base object IDs; branch names and abbreviated IDs are refused.
The repository label is a local identifier, not authenticated remote provenance.

```json
{
  "schema_version": 1,
  "targets": [
    {
      "id": "alpha",
      "repo": "/private/merge-inputs/alpha.git",
      "head": "1111111111111111111111111111111111111111",
      "base": "2222222222222222222222222222222222222222",
      "allowed_paths": ["src/settings.json"]
    },
    {
      "id": "beta",
      "repo": "/private/merge-inputs/beta.git",
      "head": "3333333333333333333333333333333333333333",
      "base": "4444444444444444444444444444444444444444",
      "allowed_paths": ["data/options.json"]
    }
  ]
}
```

The output parent must already exist, belong to the invoking user and prohibit
group/other writes. Use a new output directory for every run. All path components
must be real directories, with no symbolic links. The command requires native
POSIX descriptor-relative, non-following filesystem operations; unsupported
platforms are refused. For example:

```sh
STANDARDS_ROOT=/absolute/path/to/verified/repository-standards
umask 077
mkdir -p /private/merge-runs
"$STANDARDS_ROOT/.venv/bin/python" \
  "$STANDARDS_ROOT/scripts/merge_conflict_batch.py" \
  --manifest /private/merge-inputs/targets.json \
  --output-dir /private/merge-runs/run-001
```

Run this from any working directory. The entire manifest and path separation
are validated before output creation or candidate processing. Duplicate or
nested stores, aliased directory identities, duplicate target IDs, unsafe Git
metadata, unknown JSON fields and malformed values are refused. The output
directory must be outside every store and the executed tooling checkout; it
cannot replace or contain the input manifest. There is no repository discovery,
object acquisition, model execution, checkout, hook invocation or ref update.
Native Git may add temporary merge objects to the disposable stores.

Each target reuses the existing native-first candidate contract. `allowed_paths`
restricts the JSON conflict fallback; it does not limit every existing change in
a clean native merge tree. A native tree still needs independent verification.
An empty list is valid and allows native preview while holding every fallback
repair. Protected conflict paths remain protected even when explicitly listed.

### Results, limits and reuse

The new output directory is owner-only (`0700`). It contains `summary.json` and
one owner-only (`0600`) `<id>.candidate.json` file for each target whose candidate
command produced a receipt. Keep the complete directory private: individual
candidate receipts can contain repository source. The summary omits source and
local paths, but its target labels and bindings can still identify private work.

The aggregate binds the exact manifest bytes, the batch/candidate/repair/baseline
source files, every target declaration and the bytes and SHA-256 of each
validated receipt. An unreadable, oversized or invalid receipt is an error and
can have no accepted byte binding; a partial or rejected file can remain in the
private output directory and must be treated as untrusted. These are local
integrity bindings, not authenticated receipt provenance or proof of loaded
runtime code. Remote freshness, evidence authentication and all download, inference,
admission, promotion, write and merge authority remain false.

| Outcome | Interpretation |
| --- | --- |
| `candidate` | Native preview or structural fallback produced a proposal requiring independent verification. |
| `hold` | The candidate command refused the requested case and produced a hold receipt. |
| `error` | The coordinator could not establish a valid, bounded, matching target receipt. |
| `not_run` | The batch launch or aggregate budget prevented this target from starting. |

Every declared target is counted. `candidates_produced` and exit status `0`
require all targets to produce candidates. Any hold, error or unprocessed target
produces `incomplete` and exit status `2`; invalid input or unsafe output also
exits `2`. Neither a zero exit status nor a candidate receipt accepts a merge.
Independent targets continue after ordinary holds; a successful earlier target
does not conceal a later failure. A repeated output location is refused without
replacing earlier evidence. A retry uses a new directory and fresh exact inputs.

The manifest is limited to 64 KiB, four targets and 64 exact conflict paths per
target. Receipt readback and acceptance are capped at 4 MiB per target and
16 MiB in aggregate; these are not filesystem quotas for rejected or partial files.
Processing is sequential. The batch stops launching targets after 240 seconds;
an already running candidate retains its own 60-second Git budget and
10-second per-command deadline. This launch cutoff is not a whole-process kill
deadline: the bounded object-store walk occurs before the candidate's Git timer.
The existing object, tree, blob, conflict and proposal limits remain in force.
Large target sets must be divided explicitly; no unbounded background queue is
created.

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
  --installed-form \
  --output /path/outside-the-checkout/merge-conflict-canary.json
```

The canary first proves that native Git reports an actual textual conflict. It
then proposes a repair and compares it with a separately specified, type-sensitive
oracle before touching disposable refs. Its negative controls cover discarding
the other branch and substituting JSON booleans/floats for intended integers.
In installed form it first creates a temporary pinned installation, then runs
the batch launcher from a separate working directory against two invented stores, independently
checks both repaired documents, verifies a mixed candidate/hold result and
refuses reuse of an existing output directory while preserving all refs.
It exercises stale head/base refusal, repeat-apply refusal and compensating
rollback without changing the synthetic target branch during application.
Six batch checks cover the installed path's complete candidate, mixed hold and
repeat-output outcomes through three launcher invocations. The other 12 checks
retain their direct local repair and transaction calls. The receipt records the installation manifest digest,
runtime executable hashes/versions, dispatch count and temporary-installation
cleanup. No user repository is an input to this canary.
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
