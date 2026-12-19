# Cumulative maintenance

## Public modular preview

Dispatch [Managed remediation plan](../.github/workflows/managed-remediation.yml)
from central main with **apply off**. Choose `plan` with `public` (a bounded
rotation), `configured` (at most two reviewed observation targets per UTC
day) or one registered public `edithatogo/repo`. Download the preview
JSON for exact hashes, proposed checks and permissions, inherited community
sources and holds. A null prior permission set means unknown, not none.
`additive` selects the earlier, separate v1 remediation audit.

With the documented development environment and a read-only GitHub API
credential in `GH_TOKEN`, run the same implementation locally:

```sh
python scripts/maintenance_adoption.py plan --target configured
python scripts/maintenance_adoption.py render --target edithatogo/unimelb-thesis-template-typst --output "$(mktemp -d)/new"
python scripts/maintenance_adoption.py check --target edithatogo/scholarly-publishing-agents
```

Use `receipt --target OWNER/REPO --run-id NUMBER` for a current, received
default-branch run. Check exits nonzero on drift; a successful preview
does **not** grant delivery. No consumer checkout, command, license selection,
runner installation or secrets are needed. The [examples](../examples/maintenance/)
use synthetic commits, not authorized pins. Select `python-test` only for a
stdlib suite in `tests/`; a product with stronger local checks keeps them.
`coverage` additionally needs the separate coverage workflow's packaging,
provider and OIDC prerequisites. Typst and LaTeX need explicit document roots.

To retain a different Renovate configuration, either omit the preset capability
or review the one regular configuration file and record its exact `path` and
Git `blob` in the central target's `local_renovate`. The file stays outside
managed ownership. A changed, missing or second configuration blocks that
capability until re-reviewed; it is never replaced as part of a pin update.
An existing Dependabot update manifest also holds a Renovate proposal for
ownership review. Neither configuration is removed.

The existing estate inventory includes `maintenance-configured.json` alongside
its public rotation. Both reports are read-only. Configured targets require
a public discovery match by owner, repository ID, name and branch. Missing or
replaced targets get an unnamed hold. Inventory eligibility is not permission.
For preserved workflows, `local_push` gives the observed run ID, attempt and
contract digest at the target tip. Failed, missing or changing evidence is a
hold. These are checks on **existing** files, not a receiving receipt for
proposed files. The Typst target keeps its local `make verify`, Python checks,
privacy gate and additional engine and release requirements. No new coverage
upload or OIDC permission is requested.

## Commissioning and pause controls

The [rollout](../profiles/maintenance-rollout.json) pins the received #576
producer only under `observation`. Its rules cannot validate a consumer
declaration or reserve a hosted ledger. The separate `targets` list is
empty: adding an ID there excludes local claims **even when paused**.
Do not move an observer there without reconciling local claims and proving
the handoff. Delivery is disabled, no delivery producer is selected, all
cohorts are empty and every module is capped at observation. Do not
change it to resolve a red job. [The F03 record](../conductor/tracks/frontier_03_managed_remediation_20261113/plan.md)
records outstanding external prerequisites. A reviewed commission must bind
the pilot IDs (docs first, mixed second), exact Apps and state repository,
transaction run, bounded lifetime, independent health and prerequisite
evidence, and target work packages. The commission digest belongs to the
trusted policy; PR input and Actions variables cannot supply missing proof.
The issuing authority must renew expired evidence. A free private repository
without enforceable rollback protection is **not** a usable ledger.

The existing estate schedule and its `maintenance` dispatch share a
two-target window and one outstanding publication per target. The second
pilot requires `docs_pilot_received`; both pilots require observed CI,
a repeat with no change, a pin upgrade and a protected revert before
`mixed_pilot_received` can qualify expansion. Widen only within reviewed
cohorts, by capability: two different successful natural runs with sealed
retirements, rechecked against native jobs, not an idle run, skip, retry or
dispatch. Issue capabilities require verified issue retirements. A model
hold must not prevent deterministic-only cohorts from advancing.

### Evidence for widening

The independent commission reader records `pilots_received_at` (UTC epoch
seconds when **both** pilot suites passed for this pair and producer) and
`reviewed_retirements` in the existing digest-pinned commission. Do not
backdate the boundary when pilots change. For each independently confirmed
delivery or closure, review its target, operation, receiving evidence and
actual work. Include the lowercase SHA-256 of the **whole sealed event**
(`maintenance_capabilities.digest(event)`), not the cycle summary. Never
export the journal or let the writer supply the approved list.

The controller recomputes those digests after journal replay. It considers
only runs created strictly after that boundary and last updated no later
than the commission observation. The matching delivery or closure step must
have actually succeeded once in the matching first-attempt job. A prior
run that finished late, a green wrapper around a skipped step, or a different
retirement in the same run earns no credit. Without reviewed evidence stay
on the pilots. This verifies consistency with independent review; it does
not create that review or relax the other rollout gates.

PR evidence must bind both the reviewed head and the tested base. A later
green default-branch run cannot replace the merge's push checks. If the
branch has advanced, verify both revisions and credit only the producer
and modules proven on the integrated tree.

### Upgrade handoff

For a prequalified producer pin only, the digest-pinned commission's
`upgrade_reviews[repository_id].required_checks` must list the exact,
nonempty set of active strict ruleset contexts. Every context must name
one of the independently verified PR jobs and bind GitHub Actions App
15368. An extra local requirement is a hold, **not** a reason to remove
the protection. Pin the full active rules response at the same time in
`rules_sha256`: use `mc.digest(sorted(rules, key=mc.canonical))` with
`maintenance_capabilities` as `mc`, from `rules/branches/{branch}?per_page=100`.
A full page is inconclusive. The digest covers non-status rules, including
PR review requirements, but not off-response settings or bypass actors.
No independently reviewed inventory and digest means no handoff.

Match every selected job (also the optional, non-required ones in the
verification plan) by its check-run URL to a unique completed success
from that App at the reviewed SHA. Read all attempts, not just the latest.
Hold on incomplete evidence, rerun ambiguity or changed protection. Recheck
after reserving merge intent; an uncertain outcome requires reconciliation,
never a second mutation. This does not commission a writer, bypass native
rules or qualify a new change class.

Require `owner_audit` in the same independent upgrade review. Before handoff,
the protected reader must persist the first HMAC-SHA256 draw over the
canonical JSON array `[repository_id, number]` (numeric PR number). On
reopen, head change, retry or key rotation reuse that sealed draw. The
writer receives only those two IDs, the original lowercase `draw_sha256`,
the independently verified private checkpoint `ledger_sha256` and the
complete audit summary. Never supply a sampling key or the journal to a
public worker. Missing or unverified private state means no commission.

As of the commission observation, require `complete: true` and counts for
all prior eligible automatic merges (`eligible`), selected (`sampled`),
audited on time (`completed`) and adverse (`adverse`). Include outstanding
obligations from previous windows. Set `oldest_pending_at` to the earliest
outstanding merge time (UTC epoch seconds) or null when none remain. Do not
clear a missed deadline with a late audit; stop and require incident review.
The writer binds the [10% selection](local-ai-pr-review-standard.md)
and evidence digest into merge intent. Selection does not request pre-merge
approval. Adverse evidence or a pending audit reaching seven days stops
handoff, including during intent. These checks cannot authenticate an HMAC,
prove ledger completeness or perform the audit; those remain separate gates.

For a bad write, false closure, privacy or cost risk, regression or unknown
state, set `F03_HOSTED_COMMISSIONED` off, stop outstanding jobs and revoke
grants. Use the separate `F03_WRITER_ENABLED`, `F03_AGENT_ENABLED` and
`F03_CLOSE_ENABLED` switches, disable the target, or reduce a module's
maximum to `observe` for narrower pauses. Retain the target ID and journal,
including charges and unresolved intent. Reconcile remote reality before
resuming. Revert the affected PR through normal protections, restore the
compatible reviewed pin map together with the declaration, and verify the
receiving tip. Never force refs, delete the state history or downgrade
readers to code that cannot recognize the stored version.

### Interrupted private checkpoint

A branch can advance while the runner loses its reply or dies before
creating the immutable watermark. A normal read must still stop. Do not
reissue the delivery, restore an earlier branch, infer an unused attempt,
or use an issue or artifact as state.

Only after independent reconciliation of the incident, the remote effects,
the sealed parent and the exact child, a **recovery-only** commission may
include `recovery` with exactly `repository_id` (an enabled numeric target)
and `head` (the reviewed private child commit). Keep this information private.
Use the same protected policy digest, current main, App separation, expiry,
transaction canary and stop checks. Keep agent and closure off. This is not
an escape from the [open transaction hold](https://github.com/edithatogo/repository-standards/issues/24).

On the existing schedule only, the delivery job checks that exact ref,
each watermark back to genesis and each prefix tree. It reconstructs claims
and charges without dispatch and may create **one** next watermark with
the state App. Verify it by fresh readback. Repeating an already sealed
checkpoint is read-only. Missing access, reused event identities, drift or
a gap of more than one transition are holds. No ordinary work runs under
this commission, including on a later invocation. Recheck the checkpoint and
remote effects independently and review a separate commission to resume.

## Measuring a promotion

The preview reports inventory eligibility separately from sampled holds
and file differences. Missing observations are not zeroes. No live pilot
baseline exists yet. After the first pilot revision, append a revision to
the pin history only after independently comparing the same pilots and
modules. Keep the original history for rollback. The trusted commission
binds the sample digest, distinct author and reviewer IDs, approved review
and the regression fixture digest. A runner cannot promote itself.

Run `python scripts/maintenance_metrics.py < sample.json` on private
`baseline` and `candidate` windows (see the
[synthetic fixture](../tests/test_maintenance_metrics.py)). Include all jobs,
including unsuccessful attempts, by unique GitHub job ID and elapsed seconds
(not elapsed workflow time or billing estimates). Count PRs by unique GitHub
ID and group by target and logical change digest. Count an accepted change
only after verified receiving, excluding reversions. Record adopted targets
from verified push receipts, not discovery. A complete window must include
independently audited reversions and incorrect closures. Capture each failure
as a redacted regression case. Only aggregate counts and ratios leave this
reader. Require a strict improvement without regression on comparable
windows against the immediately preceding pin revision, not a conveniently
slower initial pilot. Neither total runner seconds nor time or PRs per
durable change may regress. A lost eligible/adopted pilot, new hold or
increased drift cannot be masked by gains on a different pilot. An empty
denominator, all-skipped window, missing review or reused jobs cannot
qualify. A successful job is necessary, not proof of complete coverage.

## Rust v1 bindings

The [central profile](../profiles/cumulative-maintenance.json) owns reviewed
consumer bindings. [Templates](../managed-files/maintenance/) compose the
standards actions, reusable workflows and existing controllers. Each consumer
keeps its own verification command, contracts, Renovate preset, source
permissions and scientific acceptance. The first adopter is digitalequity.

## How improvements enter the profile

The existing estate conformance workflow reads public workflow metadata on its
normal schedule. It checks [reference workflows](../profiles/maintenance-sources.json)
and enrolled consumers each time, plus a rotating group of 16 other public
registry entries per UTC day. It records new candidate names, exact file
identities, revision changes and unavailable targets. Match an unknown target
against the SHA-256 of its registry slug. A recorded workflow is a review lead.
No remote code is imported or executed. Private repositories are excluded.

| Reference | Reusable behaviour |
| --- | --- |
| rare-venomics | Universal health with exact Conductor pin and signed ALint in untrusted mode |
| searchright | Locked LLVM coverage, measured report retention and separate Codecov submission |
| pelican-bench | PR intake, bounded verification mutations and stale branch review |
| rcagent | Agent instruction and gitlink checks, synthetic property tests in the consumer |
| careops | Issue assessment, with deterministic labels and separately commissioned model execution |

Review a changed reference, integrate applicable changes in the central template
or existing controller, add positive and refusal tests and refresh the source
blob only after review. Keep repository-specific logic outside shared actions.
Generate the two callers from a clean checkout of a received standards revision.

```sh
pin=$(git rev-parse HEAD)
python3 -I scripts/maintenance_profile.py --repo edithatogo/digitalequity --pin "$pin" --output ../candidate
python3 -I scripts/maintenance_profile.py --repo edithatogo/digitalequity --pin "$pin" --check ../digitalequity
```

The output directory must be new. Review the diff and update the consumer
manifest, collector, Rust advisory, generated callers and local checks together.
The second command reports any byte drift in the two managed files. It never
executes the project. Do not overwrite local requirements during adoption.

## Execution and evidence

PR and merge-group jobs run drift checks, synthetic mutation cases, privacy
checks, a Cargo.lock CycloneDX inventory and LLVM coverage. Main also runs
PR and branch assessment, issue planning, conflict reconciliation and a
separate Codecov OIDC job. Only the measured artifact is passed to that job.
An accepted upload still needs a provider processing receipt.

Scheduled and manual main jobs also run universal health, community defaults
and local licence checks, ALint, OpenGrep, cargo-deny, Grype, Zizmor and
Scorecard. They produce native results, including failures on unresolved
baselines. No finding waivers or release publishing permissions are added.
The aggregate records all jobs, including failures and event-specific skips.
A successful job cannot qualify an external gate on its own.

Issue events permit additive taxonomy labels only. Workflow completions load
only the pinned producer. The startup observer accepts two reviewed workflow
IDs and blobs. The retry path requires central qualification plus the existing
`MAINTENANCE_CI_RETRY_ENABLED` switch. Leave both off until the F03 pilot
has observed an eligible zero-job failure and verified readback. Only a fresh
main push with no jobs on attempt one can be retried. A changed workflow
requires a new central review. No ordinary test failure triggers a retry.

The [Conductor controller](conductor-cycle.md) uses plan mode until commissioned.
The existing F03 writer retains issue implementation and closure, correction,
integration and merge responsibility. Neither a label nor a report authorizes
a source change. Pruning, enforcement, release, licence choice and scientific
acceptance have their own requirements. For rollback disable the retry and
Conductor switches, then revert the adoption and restore the last reviewed
pins together. Preserve prior qualification evidence.
