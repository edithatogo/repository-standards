# Paid and trial-only tooling exclusions

The universal starter and CI baseline must not depend on a paid subscription or
on a feature that stops being available after a trial. A free trial is not
evidence of a durable free entitlement. Apply this rule to the particular plan
and feature, not the vendor's entire product family: a separate genuinely free
tier can be evaluated where it meets the repository's needs and terms.

The following plan-level exclusions document the current default; they are not
claims that these vendors are installed, that their free services are approved,
or that every starter has been audited. Sources were checked on 1 December 2026;
review this list by **1 March 2027**, or earlier when terms change.

- **Snyk paid Team and Enterprise subscriptions.** [Snyk plans](https://snyk.io/plans/)
  distinguish a free plan from paid Team and enterprise capabilities. A limited
  free plan and a time-limited trial do not make paid features a free universal
  dependency. The separate free-tier pilot remains [#68](https://github.com/edithatogo/repository-standards/issues/68).
- **SonarQube Cloud paid Team and Enterprise plans.** [Sonar plans](https://www.sonarsource.com/plans-and-pricing/)
  describe a free tier and paid plans; a Team trial is time limited. Evaluate
  the free public-repository canary in [#66](https://github.com/edithatogo/repository-standards/issues/66)
  on its own merits.
- **CodeFactor paid private-repository plans.** [CodeFactor pricing](https://www.codefactor.io/pricing)
  distinguishes the no-cost Community plan for public repositories from
  private-repository plans. Some users may qualify for a separate free offer;
  do not assume that a public entitlement covers private consumers. The public
  canary is [#67](https://github.com/edithatogo/repository-standards/issues/67).
- **Codecov paid Team, Pro and Enterprise plans.** [Codecov pricing](https://about.codecov.io/pricing/)
  distinguishes free open-source and limited private use from paid plans. The
  existing coverage workflows do not establish a particular account's free
  entitlement; verify actual provider access and ingestion under [#3](https://github.com/edithatogo/repository-standards/issues/3).
- **Semgrep paid Teams and Enterprise plans.** [Semgrep pricing](https://semgrep.dev/pricing/)
  lists a free edition alongside paid plans; [usage terms](https://semgrep.dev/docs/usage-limits/)
  describe how exceeding a free limit can start a trial. A trial or paid feature
  cannot become a required baseline check. Compare free or open-source
  alternatives under [#61](https://github.com/edithatogo/repository-standards/issues/61).

Free availability does not establish coverage, privacy suitability, provider
authorization, operational value or long-term availability. A canary must have
its own scope, evidence and stop condition; avoid duplicating an existing signal
without demonstrated benefit. Do not enrol an account, start a trial or incur a
charge merely because a service appears in this list.

## Repository-specific exceptions

A proposed exception is limited to named repositories and must record the tool
and plan, accountable decision-maker, reason, applicable cost and entitlement
evidence, alternatives considered, start and review dates, and a rollback or
replacement path. Record the decision before relying on the paid feature.
An exception does not add a mandatory human PR review or a paid dependency to
universal starters. The existence of this process does not approve spending.

## Admission and review procedure

For any new or materially changed mandatory tool, record the exact feature,
version or provider plan, applicable repository visibility, durable free
entitlement or open-source licence, evidence URL and observation date, coverage
benefit, maintenance risk, and next review date. For a reusable workflow or
starter, inspect its direct dependencies, pinned callers/actions, installation
commands and inherited configuration; record unresolved nested dependencies
and external settings separately. A paid or trial-only feature is rejected for
the universal baseline even if a repository-specific exception exists. Unknown
or stale evidence is a hold, not a free entitlement. A successful upload or a
public repository alone does not prove an account's billing plan.

Review repository-specific exceptions against the same policy before use; an
expired, unapproved or unscoped exception cannot authorize adoption. Record
rejection, hold, or approved repository-specific use with a review date. Do
not remove an existing required security, coverage or CI check to make a cost
assessment pass: coordinate a qualified replacement with its control owner.
This is an evidence-review procedure, not an automated enforcement claim.

The [Wave 1 evidence and dispositions](../conductor/wave1-tooling-scorecard-20261201.md)
record the current starter and registry observations for
[#70](https://github.com/edithatogo/repository-standards/issues/70). Provider
entitlements, nested third-party behavior and future changes remain distinct
from the bounded source audit.
