# Modular reasoning and evidence standard

Policy date: 14 December 2026. Implementation and qualification are separate.
The machine-readable selection policy is [neurosymbolic.json](../profiles/neurosymbolic.json).
This extends the [Rust dependency standard](rust-dependency-selection-standard.md)
and [scientific result contracts](scientific-result-contracts.md).

## Language and reuse

Prefer Rust for new reusable deterministic kernels and adapters. Use Python only
when a needed model/runtime or an existing consumer justifies it; record the
reason and keep that adapter small. Repair an existing Python boundary in place
when rewriting it would weaken its oracle or create a second implementation.

Reuse an appropriate existing dependency before writing a general parser,
graph engine, solver or trainer. Reuse stable custom domain code when it is the
specification or no suitable dependency exists. Preserve independent small
oracles and frozen experiments. Do not add a dependency to replace a clear
bounded truth table or short traversal without a demonstrated requirement.

Share narrow contracts and implementations at established package boundaries.
Each repository retains its domain facts, policy versions and scientific
acceptance. A common wire contract does not require one universal engine.
Consumers pin exact provider revisions and own their local integration tests.

**Archived repositories are excluded from code, dependency and plan mutation.**
Re-observe repository state before every proposed write. Archive retirement is
not part of this policy. Keep private repository names, inputs and receipts out
of public rollout records; retain their local plans privately.

## Initial reusable component

[evidence-gate](../crates/evidence-gate) extracts the already exercised rcagent
DM02 disposition policy into dependency-free Rust. It is deliberately eight
checked Boolean observations and four existing dispositions. It has no model,
solver, I/O or approval authority. rcagent is the initial native consumer;
Iatonoesis already has an independent DM02 consumer comparison.

The Python oracle remains for exhaustive 256-case parity. Native adoption
requires exact-head hosted compilation, tests and consumer evidence; source
presence is not activation. Python callers may use a narrow explicitly selected
native adapter with binary identity verification. Missing or failed selected
native execution must fail visibly, never silently fall back.

## Evidence semantics

Keep source assertions, model proposals and derived conclusions distinct.
Preserve subject, jurisdiction, edition, effective time and known-at time,
source content identity and exact source coordinates. Distinguish affirmed,
negated, missing, uncertain, conflicting and inapplicable content where the
domain uses them. Missing evidence does not establish a negative.

Record execution state separately from content state: not run, unsupported,
failed and timed out are not successful assessments. Citation attachment is
not semantic support. RDF parsing is not SHACL conformance. Graph reachability
is not causal inference. A finite score and matching calibration identity are
necessary input checks, not proof of correctness.

A formal backend must state whether it checked structural conformance,
consistency, compatibility, entailment, optimisation or approximate inference.
For entailment, first establish consistent premises and then refute the
negated conclusion. Preserve solver unknown and limits. Soft loss, fuzzy truth,
top-k proof selection and model agreement must not be labelled exact proof.
Version and expose assumptions and the limits of each conclusion.

## Backend selection

Keep qualified Z3, graph, RDF, CQL and model-runtime integrations where they
already fit. Consider Rust Datalog only for a named recursive relational task.
Treat differentiable logic, temporal streaming and probabilistic logic as
different backend capabilities. Compare the smallest suitable candidates on
the same frozen contract before adopting one.

For every candidate record upstream revision, licence, build/MSRV/features,
runtime dependencies, semantic fragment, open/closed-world assumptions,
negation, contradiction, provenance, retraction and execution/resource limits.
A README speed claim, a Rust core or lack of garbage collection is not a
measured advantage. Compare cold/warm latency, peak memory, input size, result
completeness and failure behaviour on identical cases.

No automatic adoption of source-available, copyleft, commercial or solver-
licensed dependencies follows from appearing in a library matrix. Inspect the
actual applicable terms and existing repository distribution requirements.
Do not activate billing or hosted inference through this selection policy.

## Portfolio changes incorporated

- Source/citation tools: distinguish attachment from support; finite calibrated
  scores; one CiteWeft numeric grammar with explicit limits/dash policy/offsets.
- Iatonoesis: task-specific uncertainty guards; reuse existing Torch for new
  non-frozen experiments; keep independent CQL oracle and unresolved native
  runtime discrepancies visible.
- rcagent: native shared gate at existing DM02 seam; retain exact source,
  role/clock, contradiction, decision-time and printed-rounding domain checks.
- Standards Check: retain bounded truth-table and applicability oracles; add a
  general backend only for a required expressive scope.
- Oncoreg: extend T24 with typed facts, subject/edition/prerequisite predicates;
  neural extraction proposes, independent domain validation decides.
- CareOps: retain source/version/quote validation and separately assess
  entailment/applicability. Native platform business rules remain local.
- Authentext: authoritative maintained verifier; evaluate native sentence
  segmentation with protected spans and technical-text parity.
- Ontology/citation-graph consumers: reuse current RDFLib/pySHACL or petgraph
  engines; keep learned identity edges distinct from observed relationships.
- Simulation consumers: preserve lawful observations and legal transitions;
  a reward penalty is not a hard action constraint.
- Statistical/costing consumers: keep deterministic numerical/statistical
  cores; validate eligibility, provenance and reporting at explicit boundaries.
- Upstream rule-engine forks: preserve upstream relationship and semantics;
  qualify consumers rather than duplicating the interpreter.
- Matched authored scenarios: label their scope accurately; follow each
  repository's ownership and archival scope.

## Acceptance and rollout

One integrator per work package. Read actual head, archived state, local
instructions and open PR ownership before edits. Reuse existing Conductor
tracks; source reception, runtime qualification and installed-consumer adoption
are separate states. Keep current required checks and existing privacy,
scientific and operational gates.

Use frozen rule-only, learned-only and hybrid comparisons where learning is
involved. Report false support, answers on unknowns, missed escalation, source
misbinding, abstention and coverage. For replacement work, compare dialect,
numerical/null/temporal semantics and unsupported cases against an independent
oracle. Do not relabel failures or rewrite historical receipts to qualify an
upgrade. Roll back by the previous provider pin and preserve original evidence.


The [library assessment](neurosymbolic-library-selection.md) records the nine
requested candidates at inspected revisions. The machine-readable registry
keeps their build and benchmark status explicit.

## Capabilities beyond replacement

The [capability roadmap](neurosymbolic-capability-opportunities.md) identifies
source-driven invalidation, temporal review facts, constraint-informed extraction,
explanations for unresolved results and separate differentiable-learning studies.
The [public adoption record](../profiles/neurosymbolic-adoption.json) binds each
inspected repository recommendation to its source revision and actual delivery
state. Planned experiments are not installed dependencies or accepted results.
