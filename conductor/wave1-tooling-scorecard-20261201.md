# Wave 1: tooling exclusions and central Scorecard — 1 December 2026

Scope: issues [#70](https://github.com/edithatogo/repository-standards/issues/70)
and [#72](https://github.com/edithatogo/repository-standards/issues/72).
Observed central main: `c0d94d63cf3a81f16791f493c2e08a0419a8ca8e` (30 November UTC / 1 December local).
This is a source-bound evidence and decision increment, not an estate-wide
provider entitlement audit or runtime/runner admission. The existing F01,
F03, F06, #3, #30 and #180 owners retain their acceptance gates. No consumer,
security workflow, protection rule, credential, billing plan or provider
setting is changed.

## #70 — exclusion policy and source receipt

[PR #251](https://github.com/edithatogo/repository-standards/pull/251) is merged
at the observed main. Its [policy](../docs/tooling-exclusions.md) distinguishes
excluded paid/trial features from genuinely free tiers, records the review
date (1 March 2027) and requires scoped, review-dated exceptions. This increment
adds a mandatory-tool admission evidence procedure: reject known paid/trial
baseline requirements; hold unknown or stale entitlement; keep legitimate
repository-specific exceptions separate. No spending is authorized.

### Current public starter evidence

All seven tree responses were non-truncated; their heads match the earlier
[#70 observation](https://github.com/edithatogo/repository-standards/issues/70#issuecomment-7281814014).
Inspected the CI and privacy workflow YAML, Renovate configuration, applicable
package manifest/lock or Makefile, and the additional data Scorecard workflow.

| Starter | Observed head | Direct dependency/build evidence | Coverage |
| --- | --- | --- | --- |
| data | `a4b2b2aa06cba3bc875ca34f806074d2f4f7ebb3` | hatchling, hatch-vcs, pytest, pytest-cov | [CI and Codecov step passed](https://github.com/edithatogo/template-solo-data/actions/runs/43869582603/job/133306882275) |
| docs | `d928f018dceae391c6c6e3378d09ceb4fef602f7` | Markdown lint workflow | No executable coverage warranted |
| latex | `32473ee06c1d3477bec2fc78e66780b589a098f8` | LaTeX action, latexmk, qpdf, pdftotext | No executable coverage warranted |
| node | `3d5d4dc60b862b9201e339cfbedfa34ceeb55fe8` | c8 12.0.0; 55 non-root lock entries; no named excluded vendor or Codecov reference in lock | [CI and Codecov step passed](https://github.com/edithatogo/template-solo-node/actions/runs/45073737884/job/137366251359) |
| python | `33a48e8a61f9e50be531e7af6db67e34c054dac2` | hatchling, hatch-vcs, pytest, pytest-cov | [CI and Codecov step passed](https://github.com/edithatogo/template-solo-python/actions/runs/45068886043/job/137351143379) |
| rust | `be75496e698ac0c4f226815f73c9b1f16fd44f90` | Cargo manifest has no dependencies; cargo-llvm-cov and cargo-deny CI | [CI and Codecov step passed](https://github.com/edithatogo/template-solo-rust/actions/runs/46356670103/job/141642280430) |
| typst | `e05af5d54effe0f6f9a9f34c94d258d22f52ace0` | Typst, typstyle, qpdf, poppler-utils | No executable coverage warranted |

All four linked executable job step summaries show actual test/coverage
execution and a successful Codecov action step, with the pinned caller
setting `use_oidc: true` and `fail_ci_if_error: true`. This is not proof of
account tier or a current provider-side coverage report. The registry at the
observed central main describes all seven starters as public and declares
empty exceptions for each; across its 169 recorded entries no exceptions
were declared. That is a registry observation, not a live private inventory.
No repository-specific exception is granted by this record.

### Immediate inherited controls

- Python and Node CI: central `e6425228dea09637eb0a45a3787421e7bce42b3b`.
- Data, docs and Typst CI: central `ed8070a3d95364b00d197471378febc46ff1ec87`.
- Rust CI: central `90695c673d4f81e3091b0013ad30887106009fa1`;
  Rust dependency policy: `3fa29fff49268393e427ca3043fb6e1f0e49f877`.
- Privacy action: central `985503bc8eae58e7d6ef36a6e5427d0077e0193c`.
- Shared public [account defaults](https://github.com/edithatogo/.github/tree/078000775f7fa5349e315cd56e3521ca0615313f):
  inspected privacy caller, code-scanning gate and Renovate configuration.
- Shared [Renovate preset](https://github.com/edithatogo/renovate-config/blob/19c8297137dd58de7dbc83ba9de187bf7dc67e5f/default.json):
  inspected default.json, including recommended preset inheritance, rate
  limits, update rules, dependency dashboard and vulnerability alerts.

No explicit paid/trial-only feature requirement was identified in the inspected
direct configurations. No Snyk, SonarQube Cloud, CodeFactor or Semgrep call
was found there. Codecov is present in the four applicable public starters;
its plan-level exclusion remains in force, while free-tier eligibility and
real provider ingestion remain governed by [#3](https://github.com/edithatogo/repository-standards/issues/3).
Renovate provider activation remains #2. The pricing and maintenance rationale
in the exclusion policy applies to each named vendor; free canaries #66–68
are separate. The audit did not recursively resolve arbitrary third-party
actions, every transitive package, built-in Renovate presets, account-specific
billing or effective GitHub settings. Unknowns must not be reported as passes.

### #70 acceptance disposition

| Criterion | Disposition |
| --- | --- |
| Explicit exclusion list and review date | Implemented by #251; review 1 March 2027 |
| Evidence and rationale per excluded tool | Recorded in policy; admission procedure makes coverage and maintenance risk explicit |
| Exceptions require explicit reason and review date | Policy implemented; no exceptions in current registry snapshot; no approval implied |
| No paid dependencies in universal templates | Bounded direct source audit found no explicit paid-plan requirement; hold exhaustive entitlement/transitive assurance |

Keep #70 open if the last criterion requires exhaustive assurance. The
remaining observation is provider/account entitlement and nested dependency
evidence, not a reason to duplicate the merged policy or remove existing
required checks. Future mandatory tool changes must follow the admission rule.

## #72 — central Scorecard receipt and risk disposition

Latest successful main run at observation:
[46501170488](https://github.com/edithatogo/repository-standards/actions/runs/46501170488),
head `c0d94d63cf3a81f16791f493c2e08a0419a8ca8e`.
Downloaded [SARIF artifact 15419146100](https://github.com/edithatogo/repository-standards/actions/runs/46501170488/artifacts/15419146100),
16,955 bytes, ZIP SHA-256
`f1ca8f27e3555bdbbeb2a124314dd7742b59fd05218e457557fc38ca152967f7`
matches API digest. Parsed all six SARIF results. The earlier
[46436539897](https://github.com/edithatogo/repository-standards/actions/runs/46436539897)
receipt at `cadb01d0743b28f30b3ed19d98e31fd3ffbd217b` recorded the same
three categories and check scores. This is a remeasurement of findings, not
an inferred overall score.

| Check | Earlier score | Current score | Delta | Current evidence |
| --- | ---: | ---: | ---: | --- |
| Pinned-Dependencies | 9 | 9 | 0 | Four parameterized FROM locations |
| Code-Review | 0 | 0 | 0 | 0/11 approved changesets in sampled changes |
| CII-Best-Practices | 0 | 0 | 0 | No badge effort detected |

### Three owner actions and residual risk

1. **Image pinning (four SARIF findings).** At the observed main,
   [docker/Dockerfile](../security/offline-ai/docker/Dockerfile) line 4 and
   [provision/Base.Dockerfile](../security/offline-ai/provision/Base.Dockerfile)
   lines 4, 9, 10 interpolate base image arguments. The existing
   [build wrapper](../security/offline-ai/docker/build_offline.sh) requires
   a SHA-256 digest before building offline (lines 6–7, 12–13);
   [hosted qualifier](../security/offline-ai/provision/qualify_hosted.sh)
   checks named upstream digest references (line 92), passes them to Docker
   (125–127) and verifies the resulting local base digest (131–139).
   Retain those supported entry points; arbitrary direct Docker builds are
   not qualified and may bypass wrapper validation. Do not hardcode a
   second drifting image pin merely to improve a scanner score. Refer any
   additional direct-build enforcement and actual image/runner evidence to
   [#180](https://github.com/edithatogo/repository-standards/issues/180)
   and the existing offline security track; retain the finding, do not
   dismiss it as universally false-positive.
2. **Code review.** Apply the existing
   [#54](https://github.com/edithatogo/repository-standards/issues/54)
   solo-maintainer exception. Retain required automated checks, conversation
   resolution and owner recovery; do not add a second maintainer or relax
   protection. Residual risk is absent independent human review, not
   missing CI. The observed main protection reports policy-gate,
   Analyze (actions), and Analyze (python) as required.
3. **Best Practices.** Defer external enrollment/self-attestation to
   [#30](https://github.com/edithatogo/repository-standards/issues/30);
   no badge is claimed. Existing community bootstrap evidence can support
   that owner. Do not sign up, attest or represent eligibility here.

Signed releases, packaging and fuzzing remain applicability-driven under
[#54](https://github.com/edithatogo/repository-standards/issues/54) and
[the Scorecard standard](../docs/openssf-scorecard-standard.md).
No new release, publication, provider or security implementation is warranted
just to improve these three scores. The evidence supports the bounded
central remediation decision, not closure of #54, #30 or #180.

### #72 acceptance disposition

- Current actual SARIF: captured and verified.
- Top three actions: documented above, with existing owners and residual risk.
- Risk-appropriate fixes: retain existing digest-validation controls; no
  unrelated scanner or review-policy change.
- Remeasurement: current report versus previous receipt, zero delta for
  these categories. No source control changes in this increment.
- Final receiving evidence: after the evidence PR merges, verify the
  default-branch Scorecard run and actual artifact or record a concrete
  availability hold before closing #72. Do not equate a green workflow
  conclusion with the contents of its SARIF.

## Integration boundary

One documentation-only branch owns this file and the admission procedure in
the exclusion policy. No shared track or workflow is changed. Required
hosted policy and CodeQL checks must pass on the exact PR head. The local
container cannot resolve github.com and has no qualified Python 3.15.2
interpreter; the full local suite cannot be executed there. Hosted checks,
not historical local results, are the source qualification gate. Verify
receiving main and reconcile issue checklists only against observed evidence.
