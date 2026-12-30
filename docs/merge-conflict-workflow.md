# Merge conflict workflow

The integration lane belongs to F03/F06 and [issue #192](https://github.com/edithatogo/repository-standards/issues/192).
The live inventory reports what needs attention. The offline candidate tool
constructs proposals from exact Git objects. The assembly command creates a full
candidate tree; a separate trusted-callable API can check that tree against
explicitly declared checks. Consumer-suite qualification and native repository
protection remain necessary before accepting a change.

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
| Central local tooling | A pinned local installer creates one private directory and a launcher for candidate, batch and assembly commands. Each target uses its own caller-provisioned isolated bare object store; the commands do not enroll repositories or modify working clones. |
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

Use a trusted `repository-standards` checkout, the qualified CPython 3.15.1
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

The installer compares eight fixed source files with their Git blobs at the
selected full commit. The source checkout may contain unrelated changes; the
selected implementation and bootstrap bytes must match. Seven files are copied
under `scripts/`: the batch, candidate, repair, baseline and verification modules,
the bounded-process helper, and the launcher. No package installation
or additional Python dependency is needed for this standard-library-only path.

The installation contains those seven files and `installation.json`. Directories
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
zero; a hold, incomplete batch or refusal returns two. The `assemble` subcommand
below returns zero for successful structural assembly, without running a
consumer test suite or a caller's verification function.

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
| `scripts/merge_conflict_verify.py` | Recomputes the native merge, assembles a complete bound tree, and optionally runs an explicitly supplied trusted Python callable through its API. The CLI assembles only. | Structural assembly or named declared-check results; no consumer command/module loading, sandbox qualification, full-suite acceptance or remote authority. |
| `scripts/merge_conflict_install.py` and `merge_conflict_launch.py` | Install a fixed local source closure in a new private directory, then verify and dispatch candidate, batch and assembly commands. | Source and executable byte identity only; no authenticated provenance, enrollment, hook or remote authority. |
| `scripts/merge_conflict_models.py` | Plans role-specific local model candidates using immutable revisions, explicit resources and evidence bindings. | No download, inference or model promotion. |
| `scripts/merge_conflict_coding_executor.py` | Connects an exact semantic handoff to the existing local coding executor after sealed claim consumption, then independently receives the retained native candidate. | Callable composition for a commissioned supervisor; supplied runtime consistency does not authenticate admission or grant publication. |
| `merge-conflict-qualification.yml` | Exercises real Git conflicts, deterministic repair, independent oracles, local compare-and-swap and compensating rollback on invented inputs. A separate fixed external check exercises the installed assembly through a constrained container. | Source-bound synthetic receipts; actual container observations require the hosted run. Consumer-suite, authenticated-evidence and remote-writer authority remain separate. |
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

## Coding executor integration

The commissioned hosted entry point is
`maintenance_hosted.main` → `merge_conflict_hosted.scheduled_residual`, received
through [#807](https://github.com/edithatogo/repository-standards/pull/807).
It selects a qualified container worker and independent checker through the
protected commission and retains evidence in the commissioned private store.
The callable local integration below qualifies the existing `run_agent`
implementation against the same handoff/claim/proposal/receiving contracts.
Each wrapper owns its claim transition; do not nest one inside the other.
The local fixture does not qualify the hosted image's stdin/stdout protocol,
remote retention or unchanged 4 GiB sandbox. Its 9B loopback runtime is not
an admitted replacement for that hosted worker.

`merge_conflict_coding_executor.execute_handoff` composes the existing CF-D
interfaces. The supervisor supplies the exact queue, policy, operation and
repository identities, independently expected replay digest, current snapshot,
model/runtime evidence, private journal, retention/evidence directories and
trusted behavioral verifier. The function reacquires the public inputs,
checks their binding and consumes the sealed attempt before calling
`local_agent_maintenance.run_agent`. It never substitutes the generic issue
worker for the residual handoff.

This increment supports bounded conflicts in ordinary JSON object files. The
existing accurate model tier receives only copied ancestor/head/base content
and a fixed task contract
in a temporary directory. It must finish cleanly and produce one bounded
`result.json` containing a replacement or an explicit abstention. Modified
inputs, unexpected files, incomplete runs, guardrail blocks and malformed
responses are refused. The model does not receive the provider client or native
Git store. Private `coding-N.json` receipts bind input, output, model and executor
identities without retaining raw commands.

The adapter supplies a trusted submission check to the existing executor. An
attempt to finish before the result satisfies the workspace and JSON contract
returns a fixed correction message to the same agent invocation. Such a
rejection uses the original six-step budget and is recorded separately from
command-guardrail blocks. Exhaustion remains a failed consumed attempt. The
adapter repeats the output check after return; successful submission does not
establish semantic correctness or authorize a retry, publication or merge.

The existing proposal component assembles and retains the complete candidate
bundle. A separate trusted verifier checks the reconstructed tree, behavioral
requirements, unrelated changes and fresh provider state. A duplicate or
ambiguously consumed attempt never invokes the coding executor again. A failed
candidate remains negative evidence; model submission is not verification.

The caller must authenticate admission, the runtime receipt, verifier and
private journal through the existing maintenance plane. It also owns process
isolation, deadlines, resource limits, credential exclusion, egress and cleanup.
A temporary directory is not a process sandbox. This callable does not bypass
`maintenance_hosted.Session.verify`, its transaction-canary requirement, the
synthetic role registry or the disabled rollout. All authority flags stay false.

### Native integration fixture

After protected source receiving, the existing **Conflict coding native
development** workflow offers `execute_executor` alongside
`execute_development`. The additional executor fixture requires an owner manual
dispatch on `main`, both inputs true, the first run attempt and exact checked-out
source. It uses the existing pinned accurate model and a hash-locked Python
3.12.16 mini-swe-agent environment, with a 300-second process deadline. The
ordinary policy and contract tests continue to use Python 3.15.1.

`conflict_executor_qualification.py` exercises the real coding executor against
an explicitly authored residual and fixture provider/journal. It retains the
native runtime, request, response, claim, candidate and independent receiving
evidence under the existing archive's `executor/` directory. The always-run
evidence sealing step also inventories output interrupted by the process
deadline; an existing manifest is verified rather than replaced. The original-byte
signer and receiver authenticate that archive separately. The fixture does not
prove an operational private-state claim, independent task holdout, qualified
process isolation or permission to publish. Preserve a failed fixture or model
evaluation without changing its oracle or counting replay as new inference.

## Offline candidate preparation

Use the qualified Python 3.15.1 environment from the root README. The caller must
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
attributes, tree size and blob sizes. The same checks cover clean and conflicted
native result trees.
A repair receipt names Git's unresolved tree as `conflicted_tree_sha`; it contains
replacement file envelopes and no assembled repaired tree. The separate
[assembly step](#candidate-assembly-and-declared-checks) supplies that tree.

Changed, conflicted, extracted and proposed blobs retain the 128 KiB limit.
An oversized regular file may pass metadata inspection only when its exact path,
mode and object ID are identical in ancestor, head and base and remain identical
in the native result. Its contents are not extracted. Deleting it, changing its
mode, adding a second path for the same object, or renaming it does not qualify;
oversized symlinks receive no exception. Full tree, object-store, capture and
time bounds remain in force. This permits ordinary small repairs beside large
unchanged files without raising the content limit.

The JSON fallback merges independent object-key changes, including nested keys.
It treats arrays atomically, preserves exact numeric tokens and rejects duplicate
keys. Conflicting values and delete/modify ambiguities are held. Even independent
keys can interact, so the resulting document must pass separate behaviour and
contract checks. It never applies blanket `ours`, `theirs` or union resolution.

Proposal envelopes bind each input and output to its SHA-256. Paths, sizes,
nesting and file modes are bounded. CI, security, tests, evidence, policy,
dependency manifests/locks and scientific contracts are protected from this
generic repair path. An allowlist cannot override those protections. A developer
can still make an ordinary reviewed change through the owning lane. Input and
candidate text reject Git-style conflict-marker lines with runs of seven or more
characters, including nondefault marker widths.

## Candidate assembly and declared checks

[`merge_conflict_verify.py`](../scripts/merge_conflict_verify.py) takes the exact
candidate receipt bytes and a separately retained expected SHA-256, alongside
the caller's head, base and conflict-path allowlist. It reopens the isolated
object store, rederives the common ancestor and native merge, and requires the
receipt's native tree and complete conflict-path set to match. Every replacement
is rebound to the original three blobs and checked through the existing proposal
boundary. A different receipt, native tree, input revision or conflict-path set
cannot reuse an earlier binding.

For a repair, native `read-tree`, `update-index` and `write-tree` use a new private
temporary index. No working checkout or consumer index is used. The assembler
checks the new blob identities and the complete final tree inventory, including
preservation of unchanged large files, then rechecks local refs. It writes
objects to the disposable store without updating refs. A clean native candidate
undergoes the same receipt and full-tree checks without replacement files.

### Assembly-only command

Using the installation variables above, supply the expected digest retained
with the candidate receipt and a new output path under an existing private parent:

```sh
CANDIDATE_SHA256=EXPECTED_SHA256_OF_THE_EXACT_CANDIDATE_FILE
"$STANDARDS_PYTHON" -I -S -B \
  "$STANDARDS_INSTALL/scripts/merge_conflict_launch.py" \
  --installation-sha256 "$STANDARDS_INSTALL_SHA256" assemble \
  --repo /private/merge-inputs/alpha.git \
  --head FULL_PR_HEAD_SHA \
  --base FULL_TARGET_HEAD_SHA \
  --allow-path src/options.json \
  --candidate /private/merge-runs/run-001/alpha.candidate.json \
  --candidate-sha256 "$CANDIDATE_SHA256" \
  --output /private/merge-runs/alpha-assembly.json
```

The standalone module accepts the same arguments except the installation digest
and `assemble` subcommand. Both CLI transports call `assemble_candidate()` only;
there is no validator module, executable, shell command or plugin argument.
The output is a new owner-only report, outside the source checkout and object
store, with `assembled_tree_sha` and `structural_validation_passed=true`.
`requires_independent_verification` remains true. Local digest equality is an
integrity check, not authenticated provenance.

### Trusted supervising API

An already trusted supervising application may call `verify_candidate()` with
its own Python function, identity label and exact required-check names. The
function receives `(tree_sha, files, read_blob)`: an immutable complete mapping
from paths to `(mode, kind, blob_oid)`, plus a bounded reader for regular files.
It must return exactly the declared check names with actual `bool` values.
Missing or extra checks, integer substitutes for booleans, exceptions and changed
local refs do not produce a passing receipt.
Reader refusals retain the fixed `verifier_read_refused` or
`verifier_read_budget` reason. Arbitrary callback error text remains private,
and the final reference check still runs after a refusal.

This example is an independent oracle for the invented options fixture only.
Load the API from the verified tooling in the trusted supervisor; the surrounding
application supplies the already verified revisions and retained receipt digest:

```python
import json
from pathlib import Path
from merge_conflict_verify import verify_candidate

def check_options(tree_sha, files, read_blob):
    value = json.loads(read_blob('src/options.json'))
    return {'branch_intent': (
        type(value) is dict
        and type(value.get('left')) is int and value['left'] == 2
        and type(value.get('right')) is int and value['right'] == 3
    )}

report = verify_candidate(
    repo=Path('/private/merge-inputs/alpha.git'),
    head=head_sha, base=base_sha, allowed_paths=['src/options.json'],
    candidate_bytes=Path('/private/merge-runs/run-001/alpha.candidate.json').read_bytes(),
    candidate_sha256=expected_candidate_sha256,
    verifier=check_options, verifier_identity='synthetic-options-v1',
    required_checks=('branch_intent',),
)
```

At most 32 named checks, 64 blob-reader calls and 4 MiB of total returned bytes
are allowed; each read retains the 128 KiB blob limit. Unchanged large files can
be identified through the immutable tree mapping but cannot be read through this
bounded interface. The helper never follows tree symlinks or executes blob bytes.

The callable is trusted in-process Python, **not a sandbox**. Its identity is a
caller-declared label, not an authenticated source identity. The supervising
application must impose its own isolation and execution deadline; a callable
can otherwise access process capabilities or run indefinitely. This API does
not discover, import or execute commands or verification modules from consumer
content. Its read limits do not constrain arbitrary code supplied by the trusted
caller.

`checks_passed` means only that these declared checks returned true. Even that
receipt retains `consumer_suite_verified=false`, `sandbox_qualified=false`,
`remote_freshness_verified=false`, `evidence_authenticated=false`,
`verifier_identity_authenticated=false`, `write_authorized=false` and
`merge_authorized=false`. Syntax checks, linters and repository suites require
a separately qualified supervising runner; neither assembly nor a small oracle
establishes that broader acceptance.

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
The current fixture includes independent head-only and base-only files. Its
type-sensitive oracle checks the complete three-path assembled tree, and the
local transaction uses the commit built from that verified tree. Compensating
rollback must restore the exact original head tree. Receipts record
`assembled_tree_sha` and `candidate_commit_sha`.

The current canary defines 24 checks: 18 retained checks and six additions.
Installed form dispatches three batch commands and two assembly commands. The
six existing batch checks and assembly-specific additions exercise installed
transport; the fixed trusted verification callable runs directly in the canary.
This synthetic fixture does not exercise an arbitrary consumer suite or establish
an in-process sandbox.
The receipt records which installed and direct checks actually ran, the
installation manifest digest, runtime executable hashes/versions, dispatch count
and temporary-installation cleanup. Assembly transport and trusted-callable
checks remain distinct evidence. No user repository is an input to this canary.
The CLI checks that the executed source and oracle bytes match the declared
revision; a dirty or substituted source cannot produce a passing receipt.
The receipt path must be a new file outside the checkout. It is created with
owner-only permissions; existing files and symbolic links are refused.

The [3 December candidate-verification increment](../conductor/tracks/frontier_03_managed_remediation_20261113/candidate-verification-20261203.md)
records the current source changes, local qualification and independent review.
The source PR records the final source-bound installed receipt and hosted checks;
earlier canary counts are not evidence for changed source bytes. Local environment
failures remain visible in that record until hosted full-policy qualification.

### Fixed external check supervisor

`scripts/merge_conflict_external_check.py` is the bounded next step after the
trusted-callable API. It supplies that API with an external checker for the same
invented three-file fixture, using the existing installed batch and assembly
commands. It accepts an immutable standards revision and a new report path;
it has no CLI option for a consumer repository, arbitrary command, image,
verification module, credential or model.

The supervisor recomputes the complete Git tree and each file's blob identity
before staging a private view. The fixed checker independently verifies those
identities, the exact input-manifest digest and its own source digest, then
checks both branch intents and the two nonconflicting files. The source binding
includes the installed-canary sources, checker, supervisor, regression tests,
qualification workflow and existing base-image catalogue. The bytes must match
the declared commit before and after execution.

The runtime reuses the digest-pinned Python 3.15.2 image in
[`base-images.json`](../security/offline-ai/provision/base-images.json). Preparation
pulls only that existing runtime with an empty Docker client configuration;
execution uses `--pull=never`. The Docker client receives only an explicit
`PATH`, locale and private empty home. The container sees exactly two read-only
bind mounts: the fixed candidate data and trusted checker. It runs as UID/GID
65534 with isolated Python, no network, read-only root, all capabilities dropped,
no-new-privileges, default seccomp, one CPU, 256 MiB memory without extra swap,
32 PIDs and a 16 MiB non-executable temporary filesystem. The inspected container
must match the requested configuration before starting. Its checker also reports
the actual kernel, mount, environment and cgroup observations; a zero exit code
alone is insufficient.

The normal check has a 30-second deadline and a 64 KiB output limit. A separate
fixed sleep probe must hit the two-second cutoff while its owned container is
still running, then be removed. A valid Git tree containing a boolean in place
of an intended integer must fail the task oracle. Cleanup verifies container
absence; a lost create response can recover only the matching nonce-labelled
container. Failed cleanup overrides an otherwise successful check. Temporary
candidate views are removed before the result is returned.

The existing qualification workflow uploads
`merge-conflict-external-check.json` alongside the 24-check installed-canary
receipt. The external receipt records both actual installed-tree checks, the
rejected counterexample, deadline observation, runtime image identity, source
hashes and fixed failure codes. Local protocol fakes do not constitute container
evidence. The [external-check increment record](../conductor/tracks/frontier_03_managed_remediation_20261113/external-consumer-check-canary-20261203.md)
keeps those results separate from the required fresh hosted run.

Even a passing hosted synthetic receipt retains
`consumer_suite_verified=false`, `sandbox_qualified=false`,
`evidence_authenticated=false`, `model_inference_executed=false`,
`write_authorized=false` and `merge_authorized=false`. It does not select or run
a real consumer's tests, independently authenticate its own producer, prove the
Docker host trustworthy, approve a runtime for model inference, or complete the
GitHub App write/rollback canary. Those evidence and authority contracts remain
unchanged.

## Remaining operational acceptance

The remote writer uses the existing F03 control plane. Before enabling it, the
existing owners must supply and verify the following evidence:

- Complete authorized F01 inventory and F02 native protection allow/deny canaries.
- A scoped, short-lived GitHub App credential and an explicitly opted-in disposable
  repository; no credential values belong in chat, source or artifacts.
- Actual remote tests for stale base/head, permissions, protected paths, retries,
  idempotency, no overwrite, native required checks and compensating rollback.
- A qualified supervising runner for the authoritative consumer syntax, lint,
  test and security checks, with trusted check selection, process containment,
  deadlines and exact candidate/base binding. The declared-callable API alone
  does not satisfy this gate. The fixed external fixture supplies a containment
  qualification step; applying that contract to a real consumer's authoritative
  checks still requires its own source-bound evidence.
- Independently qualified model/runtime/asset evidence before any model execution.
- An opt-in `standards_check` pilot, then registry-directed consumer acceptance.

The repository's mandatory human-approval count remains zero. Automated review,
required checks and observed operational evidence are still required. A source PR
or passing synthetic canary does not complete remote activation or estate rollout.
