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

F04 owns central evidence/renderer qualification; #21 and #65 remain the
existing governance/reproducibility issues. Initial candidate consumers:
Rare Venomics (actual public engineering qualification), OncoReg-NLP (reuse
synthetic T15), Iatonoesis (existing experiment records), map-racma-hhs
(existing registry/provenance and figure manifests). Check current repo state
and parallel work before adoption; each consumer needs an exact central pin,
local compatible evidence, actual hosted checks and protected receiving
verification. Extend to other research repos based on actual applicability.
No registry mass rewrite, automated writer, mandatory human approval,
publication or weaker security gate is introduced. Central policy/structural
test acceptance is separate from consumer activation and manuscript evidence.
