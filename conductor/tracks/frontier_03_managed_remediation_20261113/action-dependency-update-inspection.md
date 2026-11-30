# F03/F05 — deterministic GitHub Actions dependency inspection

Refs #192, #24, #227, #228. Additional advisory adapter for the existing
inspection route. Reuse the already hash-locked policy PyYAML dependency.
No new runtime dependency, workflow, resolver, writer or action execution.

The CLI accepts before/after UTF-8 workflow or composite-action bytes and
independently observed Git blob IDs. Bounded YAML parsing (BaseLoader,
256 KiB, 20,000 events, depth 40, 1,000 non-local uses slots) refuses
duplicate mapping keys, aliases/anchors, explicit tags, directives and
unsupported structural ambiguity. Compare only corresponding direct job
reusable-workflow calls, workflow steps and composite-action steps.
Mask only changed literal unquoted same-action 40-hex SHA pins and, if both
are present, their simple version comment values. Compare all remaining
text exactly, including indentation, permissions, input values and commands.
Reject a supplied mask marker. No semantic YAML equivalence or complete
GitHub workflow-schema claim; quoted/mutable/dynamic/container refs stay
unsupported, local paths are not acquired or verified. Reports omit action
names, content and reference values except supplied file blob IDs.
No source authenticity, action repository provenance, release/tag
binding, transitive action trust, runner compatibility, consumer pin
conservation, full-PR approval or write authority follows from a
pin-only observation. No raw private input or reports in public artifacts.

## Actual public Renovate PR #231 diagnostic

At base 041a5063c6f2f6c69a7ab0ad850a33c9ef2929e6 and observed head
98d0dc0ca77a025937b4a3fd2b76836e66329f5f, reconstructed two exact file
pairs locally, checked Git blob identities and executed the actual inspector.

- pr-integration-plan.yml: d0bdf2318a9baa85ed1a957b20569aac11edafb4
  to 5c4e4977a870293d6aadf20b19042b13b670d9f5, three literal action
  pin updates and pin-only textual delta. Earlier head left the producer
  workflow's exact blob pin in inventory_ingestion.py unchanged. Existing
  test_inventory_provenance_workflow.py already enforces that pin and
  its signer action. No additional duplicate test needed.
- criticality-score.yml: 9a1c36a5e5c6efb97a41b826cdcaba4f9d12fe69
  to 6548947eccec9b637f48cee1c5a7a21ea1b0fd1c; zero pin changes;
  go-version changed 1.26.x to 1.27.x. Held non_pin_text_change and
  no_literal_pin_update. Tool runtime change requires separate qualification.

Re-read current #231 head cd64b548e8c4bd91b95cd3f8bfc2bb4cc186c55b.
Both workflow blobs unchanged from observed candidate; the existing owner
has updated SIGNED_WORKFLOW_SHA and ATTEST_ACTION in the existing test.
Do not duplicate that correction or presume native compatibility. Read-only
handoff in #231 comment 7256542329. Neither the whole PR nor any updated
upstream action or toolchain was executed or qualified here.

## Evidence and limits

Python 3.13.5 / PyYAML 6.0.3: initial missing-module RED, nine focused
methods passed, additional reserved-mask-marker RED failed as intended,
corrected, all ten focused methods passed. compileall passed. Exact local
source/test Git blobs 3e5347c84c23fbc11b4915c15e099f2ad879d968 and
31f19d0a0bb026c1d88d104ce767f9ca0c7d2dcd. Two public samples checked
against exact blob IDs; no full local suite because repository and
qualified Python 3.15.2 environment unavailable here. Require full hosted
policy and exact-head independent review, then receiving verification.
Base advanced via #230's disjoint bootstrap lock update during preparation;
no changes to #231 owner, #232 native canary, #196 security hold,
producer pins, existing workflows, credentials or activation.
