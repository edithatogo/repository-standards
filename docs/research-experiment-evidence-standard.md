# Research experiment evidence and pipeline documentation — v1

Owner direction, 6 December 2026. This is the common evidence contract for
research experiments, reanalyses, method/benchmark qualifications and
manuscript-generating data pipelines. Apply to relevant active consumer
repositories through reviewed, revision-pinned PRs, not indiscriminate estate
writes. Ordinary operational repositories are not enrolled by name. Existing
scientific, ethics, privacy, source-rights, reproducibility, security and
publication requirements remain authoritative. The optional FAIR score is
not a release or scientific-validity gate.

## Immutable definition and separate attempts

Use [the envelope schema](../schemas/research-evidence-run.schema.json) and
[offline reference verifier/diagram renderer](../scripts/research_evidence.py).
Do not replace a working local run manifest: link its exact versioned bytes.
OncoReg-NLP's existing T15 freeze/attempt implementation is a reuse reference,
not a second central schema to force on other consumers.

- Give each experiment a stable identifier in its owning Conductor track and
  research publication plan. Freeze the question/protocol, eligible inputs,
  inclusion/split/seed/parameters, pipeline source revision and executable
  stages/commands, environment/toolchain/locks, comparison criteria and
  applicable literature/ethics gates before scientific execution.
- Bind the definition to immutable artifact versions and SHA-256 identities.
  Compute run_id as sha256 of the UTF-8/ASCII canonical JSON definition
  (sort keys, compact separators, ensure_ascii, no nonfinite values).
  Any changed input, source revision, parameter, pipeline or environment
  definition creates a new run ID. Retain existing local stronger fingerprints
  as linked references. A rerun of the same frozen definition has a new
  attempt ID. Preserve history; do not overwrite an earlier failure or result.
- Record exact observed versions of changing API or dataset inputs; for live
  APIs include query/filter, retrieval time, page/range/count and response
  hashes where lawful. A retrospective record must say retrospective; do not
  manufacture a prospective freeze or a global release identity from a live
  observation. If versions are withheld, the public run ID is only an identity
  of the safe projection, not a complete reproducibility proof.
- For every actual attempt record observed time, commands/environment,
  runner/job/attempt receipt, failures, exclusions, held items, tests, seeds
  and tolerances as applicable. Link outputs, figures, tables, logs and
  intermediate manifest versions with content hashes; publication status
  and scientific acceptance are distinct from execution or software tests.
  Keep negative, null, failed, partial and superseded attempts with limitations.
- Preserve reviewed, rights-cleared small result summaries, manifests and
  diagrams in the repo. For larger or restricted artifacts retain the
  authorised durable location and immutable identity; use the existing
  storage/release policy (including eligible Hugging Face, DOI or approved
  institutional storage). A transient CI artifact alone is not durable.
  Record its expiry where known and a preservation hold if not archived.
  No automatic upload, publication, credential changes or admission follows.
  Never expose private hashes, sensitive paths, sample identifiers or
  restricted results in public manifests. Use a withheld disposition and
  reason without locators/hashes; keep exact private provenance separately.
- Keep the code/runner identity separate from the evidence/output identity,
  reusing the existing two-tier Merkle lineage contract. Do not require a
  file to contain its own hash or a commit to contain its own SHA. For a
  same-bundle object use a content-version label and verified file digest;
  later record the receiving commit externally.

## Dataset preservation on Hugging Face

For relevant research experiments, Hugging Face is the default durable
destination for **both eligible input datasets and derived output datasets**.
Preservation is part of the evidence lifecycle, not optional manuscript cleanup.
Use the existing canonical dataset repository and dataset-estate registry;
reuse already-preserved identical source objects by exact immutable reference.
Do not create a repository or duplicate a snapshot solely for a new attempt.
Preserve original source bytes (Bronze), qualified derived tables and
transformation manifests (Silver), and approved analytical results, tables
and aggregate evidence (Gold), according to the consumer's existing storage
contract. Small manifests, code, diagram sources and paper-claim links also
remain versioned in Git.

Each evidence reference records the dataset repository, exact commit (not a
mutable branch or tag alone), file path, SHA-256 of original bytes, source
edition, rights and retention disposition. For derived outputs also retain
the originating run/attempt, pipeline and input identity; link the existing
local manifests rather than duplicate their schemas. Maintain immutable
historical versions, including negative or failed results when approved for
preservation. Verify the source-specific licence, data classification and
permitted destination visibility before a transfer; use a scoped authorised
credential, expected-parent commit and no unreviewed overwrite. Verify
read-back of exact remote objects and record the resulting commit and
transfer receipt before claiming preservation. A local or expiring CI file,
a dataset card, or an attempted upload is not durable preservation.

If rights, privacy, storage or authorised write access prevent Hub storage,
record an explicit hold and an approved alternative durable location when
available. Do not publish restricted clinical data, identifying source
digests, private manifests or unqualified results; use the existing withheld
disposition and retain permitted private evidence separately. Never change
visibility, weaken access restrictions or bypass a failed transfer. This
requirement does not grant scientific admission, journal publication or a
new automatic writer. The existing envelope schema and verifier remain the
common interface; consumer-specific release manifests and transfer receipts
supply the additional source and storage details.

## Diagrams

Every material analysis pipeline should retain editable diagram source:
BPMN 2.0 XML with diagram interchange geometry and a Mermaid process
flowchart, both tied to the same versioned stage graph and code revision.
An ER diagram describes entity keys/cardinalities and lineage; add domain ER,
data-flow, DAG, state, sequence or statistical-design diagrams as materially
useful. ER lineage is not a substitute for domain schema or clinical reasoning.
Mark unavailable/not-applicable diagrams with reasons instead of inventing
workflows. Diagrams show actual stages, guards, exits, unknowns and holds;
never imply an unexecuted stage passed. Keep inputs/outputs separate from
process diagrams, and distinguish observed from proposed workflows.

Prefer existing generators. For small acyclic stage graphs the shared
renderer emits non-executable BPMN 2.0, Mermaid flowchart and a generic
evidence-lineage ER diagram from steps (id, label) and edges (from, to).
Its simple linear layout and lack of executable gateway semantics are
intentional limits; use authored BPMN for complex control flow and domain
ER for actual data schemas. The renderer does not run the workflow.
Preserve generated sources, compare them with regeneration and pin versions.
Preview/render in the consumer's existing diagram viewer if available.
XML structure and reference checks are not full BPMN XSD or visual certification.

## Repository structure and manuscript reuse

Reuse local experiment directories and existing receipts. Suggested:
research/experiments/<experiment-id>/<definition-version>/ with immutable
run/attempt envelopes, input/pipeline manifests, outputs, diagram sources
and a README explaining questions, methods, gates, conclusions and
limitations. Use an existing publication register or a claim-to-result table
linking each manuscript table/figure/claim to the exact attempt, output and
analysis version; record retrospective gaps explicitly. Do not create one
paper or track per technical capability.

The central verifier checks envelope shape, stable definition fingerprint,
reference dispositions and basic identity constraints. It does not
authenticate provenance, read referenced artifacts, verify source bytes,
certify diagrams, grant data rights or establish scientific reproducibility.
The caller must independently verify actual artifacts, qualified execution,
source/consumer status and durable preservation. Use the already pinned
fastjsonschema dependency and offline checks, no new runtime dependency.
Run from an exact reviewed standards checkout:

    python scripts/research_evidence.py verify path/to/run.json
    python scripts/research_evidence.py render path/to/graph.json path/to/new-directory
    PYTHONPATH=scripts python -m unittest discover -s tests -p test_research_evidence.py -v

The renderer creates files exclusively; use an empty existing directory for
regeneration rather than replacing historical diagram evidence.

## Delivery and acceptance

F04 owns central evidence/renderer qualification. [Issue #21](https://github.com/edithatogo/repository-standards/issues/21)
retains the research-evidence requirements and consumer acceptance;
[#65](https://github.com/edithatogo/repository-standards/issues/65) owns research
tooling and reproducibility adoption, and [#118](https://github.com/edithatogo/repository-standards/issues/118)
coordinates applicable scientific consumers. [#370](https://github.com/edithatogo/repository-standards/issues/370)
is closed as a duplicate, with its outstanding requirements preserved in #21.
#19 retains its verification-receipt scope. [PR #371](https://github.com/edithatogo/repository-standards/pull/371)
received the single central envelope/renderer; rendered-export, claim-to-result,
historical-witness and consumer-acceptance gates remain open. Initial candidate consumers:
Rare Venomics (actual public engineering qualification), OncoReg-NLP (reuse
synthetic T15), Iatonoesis (existing experiment records), map-racma-hhs
(existing registry/provenance and figure manifests). Check current repo state
and parallel work before adoption; each consumer needs an exact central pin,
local compatible evidence, actual hosted checks and protected receiving
verification. Extend to other research repos based on actual applicability.
No registry mass rewrite, automated writer, mandatory human approval,
publication or weaker security gate is introduced. Central policy/structural
test acceptance is separate from consumer activation and manuscript evidence.
