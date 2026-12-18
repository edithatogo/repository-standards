# Cumulative maintenance for Rust repositories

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
