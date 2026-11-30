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

Issue [#70](https://github.com/edithatogo/repository-standards/issues/70) remains
open until the applicable starter configurations and any existing exceptions
are checked against current evidence.
