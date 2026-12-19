# Evidence gate

A dependency-free Rust extraction of the existing rcagent DM02 disposition
contract. This is a shared decision boundary, not a new inference engine.

Source reference: [rcagent decision_model_contracts.py at 379669b](https://github.com/edithatogo/rcagent/blob/379669bbe71495bae9542cd4afa04dbd3edf7afc/tools/decision_model_contracts.py).
The existing Python implementation remains an independent parity oracle.
The first native consumer is rcagent; its existing request/result/source validator
remains authoritative. Iatonoesis already compares this DM02 boundary.

Supply every GateInput field from checked broker context. Never map a model's
self-reported validity, calibration or permission directly into these fields.
Vetoes abstain; hard review or source conflict escalates; invalid, uncalibrated
or uncertain evidence abstains. Only the remaining cases become a candidate for
review or an already-authorised bounded continuation. No result approves a
clinical decision, publication, release, write or operational activation.

Use an exact Git revision and qualify each consumer against its independent
oracle. This crate has no dependencies and no automatic Python bindings.
A Python adapter is justified only by an existing consumer/runtime need.
Unknown content, failed execution and unsupported semantics remain distinct in
the owning domain's contract; this gate does not replace those contracts.

## Explanations and hypothetical comparisons

`explain_disposition(input)` adds an `ExplainedDisposition` containing the same
disposition and ordered `GateReason` codes. The explanation contract is
`evidence-gate-explanation.v1`; `gate_disposition` and `evidence-gate.v1` retain
their existing behavior. Both functions consume the same checked broker inputs.

Reasons identify only the tier that decided the outcome: privacy/authority veto,
required review/source conflict, validity/calibration/uncertainty, or the final
candidate/eligible-continuation case. For example, a privacy veto with conflicting
sources reports `privacy_veto`; it does not imply the source conflict disappeared.
Reason codes contain no source or model text. They describe supplied observations,
not proof that those observations are true.

A consumer can assess a separately labelled hypothetical input and compare it
with the baseline. Keep the baseline immutable, make every changed field explicit,
bound the number of evaluations, and preserve the independent oracle for both
results. Hypothetical removal of a veto or addition of evidence cannot grant
permission or replace the accepted assessment. The provider performs no mutation
and does not recommend which input should be changed.

## Validation

```sh
cargo fmt --manifest-path crates/evidence-gate/Cargo.toml --check
cargo test --manifest-path crates/evidence-gate/Cargo.toml --offline
cargo clippy --manifest-path crates/evidence-gate/Cargo.toml --all-targets --offline -- -D warnings
```

The hosted lane pins Rust 1.100.1, matching the current central Rust starter.
The manifest's MSRV is a compatibility target, not an observed qualification
of every compiler/platform. No performance improvement is claimed.
