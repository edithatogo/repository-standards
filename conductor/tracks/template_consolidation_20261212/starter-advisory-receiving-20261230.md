# Starter receiving observation — 30 December 2026

**The original-identity monitor remains failed; four upstream records are now
unreviewed.** This is a new observation on received commit
[`28ce70a9c7a89667e36181a13911ef3fac4e0dfc`](https://github.com/edithatogo/repository-standards/commit/28ce70a9c7a89667e36181a13911ef3fac4e0dfc),
separate from the [earlier two-ID and tar8 compatibility assessment](tar8-compatibility-20261230.md).
That assessment and its original receipts are preserved without changing their
counts, source identity, failed compatibility results or unexecuted gates.

## Original receiving evidence

[Starter run 52638452286](https://github.com/edithatogo/repository-standards/actions/runs/52638452286)
finished with six successful jobs and two failures. Node job `162893944875`
completed at `2026-12-29T23:38:48Z`; docs job `162893944798` completed at
`2026-12-29T23:38:54Z`. Both ordinary npm audits reported zero vulnerabilities
before the separate advisory-set monitor failed closed. No new audit or package
execution was performed for this documentation reconciliation.

Original archive IDs `18193184153` and `18194413001` contain byte-identical
8,258-byte JSON responses, SHA-256
`sha256:b11e3d443f097ee113cb15d0ab6b26bcfbe24d0632f680ba202e7585cd7a237a`.
All 24 records in the earlier observation remain unchanged. The new response
adds [GHSA-2h56-6pjq-xv8m](https://github.com/advisories/GHSA-2h56-6pjq-xv8m)
and [GHSA-5vw7-xqq4-x9hg](https://github.com/advisories/GHSA-5vw7-xqq4-x9hg).
Together with the previously unreviewed
[GHSA-9pfw-68pj-348w](https://github.com/advisories/GHSA-9pfw-68pj-348w)
and [GHSA-hjrx-998g-jwmr](https://github.com/advisories/GHSA-hjrx-998g-jwmr),
the current monitor reports four unreviewed records out of 26. All 22 previously
reviewed canonical record hashes still match; none disappeared. No new record
has been admitted.

The entire `tooling/npm-cli` subtree remains
`c210109ce129657b15fb68923fd65ea5ac3d004b` before and after PR #798. Its helper,
manifest, npm lock, private tar7 distribution and no-init boundary are unchanged.
PR #798 repairs the separate Renovate validation graph; it does not repair or
adjudicate the Starter distribution. Ordinary audit zero is not evidence that
the private backport covers the four records.

## Continuing acceptance and ownership

The existing `template_consolidation_20261212` distribution owner retains this
work. The reviewed tar8 assessment remains a rejected unsupported-major
substitution: both stream entry points fail before codec cases and the ordinary
npm packaging operation fails. No generated-Starter pass, upstream defect or
security correction is inferred from those results.

The owner still needs a maintained compatible npm/pacote graph or a separately
reviewed source-backed correction, followed by the unchanged graph, ordinary
CLI/stream/Starter, audit, original-identity, independent review, hosted and
protected-receiving requirements. The no-init restriction, private donor holds,
owner-operated retirement and offline-deployment gates remain open. This
Conductor-only candidate changes no package, archive, lock, monitor, admission,
workflow or test threshold and does not claim that Starter is fixed.

The [structured observation](starter-advisory-receiving-20261230.json) binds
the original provider jobs, both archive digests, prior reviewed assessment,
independent review, unchanged source and the new 26-record comparison. Its
documentation candidate still requires its own review, CI and receiving; those
are separate from the already observed PR #798 results.
