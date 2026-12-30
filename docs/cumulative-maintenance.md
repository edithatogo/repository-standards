# Cumulative maintenance

## Roll out centrally first

Start with **Estate conformance** on central main. Its existing daily schedule
(18:17 UTC), push and manual inventory job need no per-repository installation.
In the `maintenance-inventory-RUN-ATTEMPT` artifact, read
`maintenance-intake.json` beside the inventory, both cumulative previews and
`maintenance-observers.json`. The observer preview compares configured callers
to a received producer, not to an arbitrary PR head. Failed or incomplete reads
are not empty queues. Retain the original and reobserve the affected IDs.

The rotation covers configured sources and consumers plus up to 16 additional
public registry matches, not private repositories. Intake skips PRs and disabled
issue trackers. It checks repository identity, visibility, branch revision and
open-item totals; ambiguous or changing inventories and reads over 500 open
items per repository fail that target, not its peers. No raw issue text,
free-form errors or incoming labels are retained. A version digest is for
comparison only: the [issue coordinator](issue-lifecycle.md) must re-read the
issue and comments and match an enrolled package before any work.

For each numeric repository and issue, take the smallest existing next step:

- **Quality:** use the existing conformance audit for execution applicability,
  harness, deterministic tests, workflow controls and rulesets; the modular
  preview below for community, Renovate and coverage. Verify provider health
  before retiring Dependabot, and real coverage ingestion before claiming it.
  Related issue numbers are same-repository dependencies, not completed tasks.
  Keep unmapped criteria in scope. A checked box is not independent evidence.
- **CI recovery:** verify the original run, current attempt, head, check suite
  and logs. Use the [existing recovery path](../scripts/maintenance_ci_recovery.py)
  only on its admitted targets. A failure link does not authorize a retry.
- **Package, Conductor or acceleration:** find the existing track, linked PR and
  native test before creating a package. **Taxonomy:** use the existing label
  planner. Leave dependency dashboards to Renovate and keep holds explicit.
- **Linked work:** check the GitHub parent and sub-issues before starting a
  new package. Only same-repository parent numbers are projected. An open
  blocking dependency holds the lead, even when a recipe matches. Missing
  dependency or sub-issue summaries make the target unknown. A local
  Conductor track reference in an owner issue routes otherwise residual work
  to track review, not execution. Recheck relationships live before acting.
- **Residual:** ask only for current-issue intent after independent admission.
  Never send this artifact or live text into synthetic prompt qualification.
  Unknown intent is an abstention. Duplicate ranking needs separate eligibility.

Distribute only consumer-local changes. Use **Managed remediation plan** on
received main with `apply` off. Start with the configured observer, then the
public modular preview. Change only rendered files in an ordinary integration
PR, verify with `check` then `receipt`, and expand independent consumers in
parallel. Revert a failing caller to the last verified pin. Do not upgrade a
healthy caller just because an unrelated central commit advanced the pin.
The preview does not commission execution, billing, private access or writes.

## Shared PR observer deployment

The `pr-observer` component of the existing adopter renders a small caller and
configuration for the shared bounded observer. Its first registered consumer is
PelicanBench. The central implementation owns PR/CI observation, fair scheduling,
artifact validation and the unexecuted agent handoff queue. The reviewed
[observer profile](../profiles/maintenance-observers.json) binds each consumer's
numeric identity, default branch, actual CI names, required checks, Conductor
track, verification instructions and dependency policy.

From a clean checkout of a received standards revision, with the existing
read-only GitHub credential in `GH_TOKEN`:

```sh
python scripts/maintenance_adoption.py plan --component pr-observer --target configured
python scripts/maintenance_adoption.py render --component pr-observer --target edithatogo/pelican-bench --output ../pelican-observer-candidate
python scripts/maintenance_adoption.py check --component pr-observer --target edithatogo/pelican-bench
python scripts/maintenance_adoption.py receipt --component pr-observer --target edithatogo/pelican-bench --run-id NUMBER
```

The existing **Managed remediation plan** Actions form exposes the same
`component` choice. Select `pr-observer`, keep `apply` off, and choose a mode
and enrolled target. It retains the preview report and, for render mode, the
generated files. No deployment token or local setup is needed for this preview.

The observer CLI rejects staged, unstaged and untracked producer changes before
opening its API client. Ignored runtime caches are permitted. Keep generated
output and reports outside the producer checkout, as the Actions form does.
All four modes verify the public central repository's numeric identity and
default-branch history. The selected pin must be that branch's current commit
or a proven ancestor; a later central merge does not invalidate an older received
pin. A PR implementation SHA that has not reached that history is held, even
when its files can still be fetched.

Successful reports include `producer_reception`, recording the observed central
branch, revision, tree, selected pin and identical/ancestor relation. Missing,
divergent, inconsistent or changed producer evidence yields
`unverified_observer_producer` with no generated files or acceptance receipt.
Resolve that hold by selecting a clean, received producer revision and repeating
the preview. The pure `render()` function remains an inert configuration helper;
its output alone does not establish producer reception or deployment readiness.
History membership does not replace the producer's hosted policy qualification
or the consumer's native checks and receiving evidence.

`render` requires a new output directory. It never modifies a consumer checkout.
Repeated rendering from the same source produces identical files; `check`
compares those bytes with the current consumer. The two managed files are
`.github/repository-maintenance.json` and
`.github/workflows/repository-maintenance.yml`. Review an existing-file change
as one integration PR, retaining repository-owned instructions and checks.
The observer profile does not replace native workflows, dependency locks or
rulesets. An existing separately pinned conflict caller remains subject to its
consumer's coupled-update contract.

To enroll another public repository, first review its current default branch,
numeric identity, actual workflow/check names, maintenance instructions and
overlapping work. Add that exact binding to the observer profile and reconcile
the existing estate registry. Receive the central profile before generating the
consumer's files at its immutable commit. Validate the consumer configuration,
run its full native harness, obtain independent review, and verify the final PR
checks and receiving observer. Consumers can progress in parallel with one
integrator per repository. The same render/check path supports later upgrades;
do not rewrite an existing deployment PR from an outdated snapshot.

The reusable workflow binds its executing `job.workflow_sha` to the caller's
pin before checkout. Validation reads proposed configuration as data and runs
only the central implementation. Observations read the trusted default branch
and live public metadata. Both modes have read permissions only. Neither mode
executes a consumer-supplied command or starts a model. No extra secrets or paid
runner are required. The shared implementation keeps the original 80-read,
420-second observation limits, finite PR scheduling cycle and two-item handoff
limit. Source changes require fresh observations; previous CI results are never
restored as acceptance evidence.

When the complete live inventory and the plan both contain zero PRs, the
observer records `cursor_state: not_needed`. It skips the scheduling archive
lookup and leaves the position empty. It still collects default-branch
diagnostics and verifies the source again. The next nonempty inventory resumes
the normal history lookup. A lookup failure with work pending holds the queue.
For an unavailable history read, `scheduling.cursor_failure` names the step
(`runs`, `artifacts`, `download` or `comparison`) and includes a numeric
`http_status` only when the provider supplied an HTTP error status. An empty
queue grants no CI acceptance, repair, inference or merge authority.

`receipt` verifies the current consumer files and source, native workflow/run
identity, attempt, successful observation steps and unchanged readback. It
establishes reception of this observer only. Repository-wide test success,
ruleset acceptance, an executed repair and a dependency merge retain their own
evidence. A new producer pin starts a fresh scheduling cycle because artifacts
from a different producer are ineligible.

This component extends the existing installer with an ordinary reviewed PR
path. The separately commissioned F03 unattended writer, settings writer and
model execution retain their existing prerequisites below. Installing the
observer does not satisfy those gates or register a new autonomous writer.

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

### Preserve consumer-owned assurance

The [Align source enrollment](../conductor/tracks/frontier_03_managed_remediation_20261113/align-enrollment-20261220.md)
keeps its existing pinned collector, measured Rust/Python coverage, isolated
Codecov submissions and native test-effectiveness evidence. It does not copy the
collector or run the donor's literal mutation cases against Align's thin adapter.
Its reviewed `external_jobs` map may select only `coverage`, `codecov`,
`mutation` and `conductor`; coverage and upload ownership stay together. Each
entry names a workflow ID already in the consumer's reviewed source binding,
actual check names and a bounded scope description. A profile cannot supply a
passing external result.

The renderer removes those complete jobs and recomputes the aggregate's
dependency list. Managed failures, missing jobs and unexpected skips still fail.
For such a consumer, `all_passed` is explicitly scoped by
`all_passed_scope: managed_jobs_only`. The receipt also retains every external
workflow/blob/check binding with `status: not_observed` and sets
`external_assurance_complete: false`. A green managed aggregate does not claim
those external checks ran or that enrollment is operationally qualified.

Align's plan checks a separately pinned standards checkout through
`conductor/standards-lock.json`; the observed consumer has no Conductor gitlink
or reviewed alias. Its `external_conductor_contract` names that local declaration
and the generated policy checks its presence. The existing native plan must
still validate the declaration. No Conductor execution job or invented gitlink
is generated. Startup retry remains unqualified. The `opengrep_source_path`
selection is `scripts` for the existing Python scanner, and `runtime_label`
changes only the explanatory step name. Other consumers retain their prior
gitlink, alias, `tools` source scope, runtime and generated bytes by default.

An optional `opengrep_reviewed_findings` profile string forwards a canonical
repository-relative `.json` path to the existing scanner's `reviewed_findings`
input. Consumers without either OpenGrep selector retain their existing caller.
The string and the `reviewed_opengrep_findings` boolean below are mutually
exclusive, including when that boolean is false. Empty values,
non-string values, traversal, expressions, reserved template markers and non-JSON
paths are rejected using the existing bounded relative-path validation and
literal-file checks. The renderer does not validate or
create the consumer declaration: the [OpenGrep contract](opengrep-sast-standard.md)
still requires its tracked source/index identities, complete finding census and
independent review references. Missing or stale evidence remains blocking.
The Align candidate selects `.github/opengrep-reviewed-findings.json` following
the [independent automated review](https://github.com/edithatogo/align/pull/8#pullrequestreview-6428146774)
of consumer source `c34c500c0a597471b9740268fdeae2729e42907c`. The unchanged
canonical validator accepted its staged exact-source declaration with one
preserved native finding, one reviewed-not-applicable finding and zero
undisposed findings. Digital Equity retains its fixed-path boolean selection
below. Deliver the
Align caller with that tracked declaration and unchanged reviewed source;
hosted and receiving acceptance remain separate.

Render candidates only from the received producer revision and preserve the
consumer's independently owned workflows. Re-review workflow blobs when the
consumer source changes. Historical run receipts, source enrollment, generated
drift checks and future receiving/operational qualification remain separate.

Only an explicit `reviewed_immutable_markdown` boolean set to true adds
the health input for `.github/health-immutable-markdown.json`. Digital
Equity uses this for independently reviewed historical files. The health
action checks each literal path, Git index entry and SHA-256 before
omitting those exact bytes from Markdown formatting checks. Spelling,
link and other controls still apply. New consumers include every Markdown
file by default. A workflow edit also requires a new reviewed blob ID for
startup observation. That review leaves retry disabled.

The existing `reviewed_opengrep_findings` boolean set to true forwards
`.github/opengrep-reviewed-findings.json` to the existing
[exact-finding disposition contract][opengrep-dispositions].
Digital Equity opts in; consumers without either selector retain the default
blocking scan. Digital Equity's scanner still checks `tools` with the same
engine, rules and severities.
Its declaration binds every scanned source hash, each complete native
finding fingerprint and a real independent GitHub review permalink. Missing
data, source drift, new or stale findings and scanner errors remain failures;
raw counts remain visible. Forwarding the input does not create review or
acceptance. After regeneration settles every scanned source file, receive
the exact declaration and generated caller together, then qualify the
consumer's actual scheduled or dispatched scan.

[opengrep-dispositions]: opengrep-sast-standard.md#10-december-2026-exact-reviewed-finding-disposition-candidate

## How improvements enter the profile

The scheduled estate conformance job compares two public owner listings and
the account's public count before looking up any named repository. Only active
public originals with PRs enabled, a matching registry name, numeric ID and
default branch can enter the observation sample. The producer and account
defaults stay outside it. A governance hold permits observation only.

Within that set the job checks [reference workflows](../profiles/maintenance-sources.json)
and profile consumers each time, plus up to 16 other repositories per UTC day.
Missing entries take no rotation slots. The job reads workflow metadata at
the recorded commit and checks the head and repository identity again.
It discards names on a failed check. An unknown result records the read stage
and the HTTP error status when available. A partial or empty sample returns
failure with `observation_complete` set to false. The independent public
aggregate retains its own coverage and expiry.

Changed files and new candidate names are review leads. No remote workflow
code is imported or executed. Observation grants no enrollment or write access.

| Reference | Reusable behaviour |
| --- | --- |
| rare-venomics | Universal health with exact Conductor pin and signed ALint in untrusted mode |
| searchright | Locked LLVM coverage, measured report retention and separate Codecov submission |
| pelican-bench | PR intake, bounded verification mutations and stale branch review |
| rcagent | Agent instruction and gitlink checks, synthetic property tests in the consumer |
| careops | Issue assessment, with deterministic labels and separately commissioned model execution |

The [public review record](public-maintenance-sources.md) separates donor
changes, native push evidence and historical source pins.

Review a changed reference, integrate applicable changes in the central template
or existing controller, add positive and refusal tests and refresh the source
blob only after review. Keep repository-specific logic outside shared actions.
Generate the two callers from a clean checkout of a received standards revision.

```sh
pin=$(git rev-parse HEAD)
test "$(.venv/bin/python --version)" = "Python 3.15.1" || exit 1
.venv/bin/python -I scripts/maintenance_profile.py --repo edithatogo/digitalequity --pin "$pin" --output ../candidate
.venv/bin/python -I scripts/maintenance_profile.py --repo edithatogo/digitalequity --pin "$pin" --check ../digitalequity
```

The output directory must be new. Review the diff and update the consumer
manifest, collector, Rust advisory, generated callers and local checks together.
The second command reports any byte drift in the two managed files. It never
executes the project. Do not overwrite local requirements during adoption.

## Execution and evidence

PR and merge-group jobs run drift checks, synthetic mutation cases, privacy
checks, a Cargo.lock CycloneDX inventory and LLVM coverage. They also compare
the event's base and head through GitHub dependency review, using the central
Source quality settings: all dependency scopes, low severity and above, no
project checkout and no PR comments. Missing, failed, cancelled or skipped
comparison evidence blocks the aggregate on these two events. It is not a
replacement for the existing Rust advisory and scheduled dependency checks.
Main also runs
PR and branch assessment, issue planning, conflict reconciliation and a
separate Codecov OIDC job. Only the measured artifact is passed to that job.
An accepted upload still needs a provider processing receipt.

Scheduled and manual main jobs also run universal health, community defaults
and local licence checks, ALint, OpenGrep, cargo-deny, Grype, Zizmor and
Scorecard. They produce native results, including failures on unresolved
baselines. No release publishing permissions are added.
The aggregate records all jobs, including failures and event-specific skips.
Its `all_passed` field means every job required for that event succeeded and
every ineligible job was skipped; a healthy PR does not claim scheduled scans
or a main-only coverage upload ran. Any other result returns a failing exit.
A successful job cannot qualify an external gate on its own.

Issue events permit additive taxonomy labels only. Workflow completions load
only the pinned producer. The startup observer accepts two reviewed workflow
IDs and blobs. The retry path requires central qualification plus the existing
`MAINTENANCE_CI_RETRY_ENABLED` switch. Leave both off until the F03 pilot
has observed an eligible zero-job failure and verified readback. Only a fresh
main push with no jobs on attempt one can be retried. A changed workflow
requires a new central review. No ordinary test failure triggers a retry.

The generated workflow has one narrowly scoped Zizmor disposition on the
`workflow_run` trigger. Independent review confirmed that it executes only the
pinned producer, never triggering-run code, artifacts or logs. Job guards and
the recovery reader bind the public repository, current main push, first
attempt and reviewed workflow identity. The observer has read permissions;
the separate retry writer remains disabled by both policy and the switch.
Changing those boundaries or qualifying the writer requires renewed review.
Other Zizmor findings remain blocking.

Each event job retains one compact receipt for fourteen days, including a
failed attempt when a report can be produced. The fixed-command wrapper keeps
raw issue reports only in bounded memory. Artifacts contain numeric issue or
workflow identities, reviewed taxonomy labels and enumerated outcomes, bound
to the repository, source revision, producer, run and attempt. Issue titles,
bodies, arbitrary labels and free-text errors are never copied to the receipt.
The original command failure remains a failure; missing, malformed, oversized
or timed-out reports cannot produce successful evidence. Label acknowledgements
are not independent readback, and a startup observation is not repair evidence.
The receipt adds no retry, source-write, merge or release authority.

The [Conductor controller](conductor-cycle.md) uses plan mode until commissioned.
The existing F03 writer retains issue implementation and closure, correction,
integration and merge responsibility. Neither a label nor a report authorizes
a source change. Pruning, enforcement, release, licence choice and scientific
acceptance have their own requirements. For rollback disable the retry and
Conductor switches, then revert the adoption and restore the last reviewed
pins together. Preserve prior qualification evidence.
